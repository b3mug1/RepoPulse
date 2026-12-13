"""
Celery tasks — the actual background work.

Design decisions
────────────────
• Each task is a *thin wrapper* that sets up a sync DB session (Celery
  workers are synchronous) and delegates to the analysis pipeline.
• We use asyncio.run() inside the task because our GitHub client and
  Gemini client are async. This is a pragmatic choice that avoids
  running a separate async Celery worker.
• The task updates Analysis status at every major phase so the frontend
  can show progress.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import structlog
from sqlalchemy import create_engine, delete, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.auth import decrypt_github_token
from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError
from app.core.metrics import metrics
from app.domain.entities import AnalysisStatus, CommitStats
from app.domain.services import (
    aggregate_contributors,
    calculate_bus_factor,
    calculate_repository_health,
    compute_activity_windows,
    compute_avg_commit_size,
    compute_avg_time_between_commits,
    compute_ci_signals,
    compute_code_churn,
    compute_commits_per_day,
    compute_commits_per_month,
    compute_governance_signals,
    compute_issue_metrics,
    compute_pr_metrics,
    compute_release_metrics,
    compute_security_hygiene,
    detect_watchlist_alerts,
)
from app.infrastructure.database.models import (
    AnalysisModel,
    CommitStatsModel,
    ContributorModel,
    RepositoryModel,
    UserModel,
    WatchlistModel,
)
from app.infrastructure.external.gemini_client import GeminiClient
from app.infrastructure.external.github_client import GitHubClient
from app.infrastructure.cache.redis_cache import RedisCache, CachedGitHubClient
from app.infrastructure.jobs.celery_app import celery_app

logger = structlog.get_logger(__name__)


def _peak_rss_bytes() -> int | None:
    """Return the process lifetime peak RSS on supported Unix platforms."""
    try:
        import resource
        import sys
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(peak if sys.platform == "darwin" else peak * 1024)
    except ImportError:
        return None


def _safe_error_message(exc: Exception) -> str:
    if isinstance(exc, ExternalServiceError):
        detail = str(exc).lower()
        if "not found" in detail:
            return "Repository not found or not accessible. Check the owner and name."
        if "rate limit" in detail:
            return "GitHub is temporarily limiting requests. Please retry later."
        if "authentication" in detail:
            return "GitHub authentication failed. Ask the administrator to check the configured token."
        if "network" in detail or "timeout" in detail:
            return "GitHub could not be reached. Please retry."
        return "A GitHub service error prevented the analysis. Please retry."
    return "The repository could not be analyzed because of an unexpected internal error."


def _get_sync_session() -> Session:
    settings = get_settings()
    engine = create_engine(settings.sync_database_url, pool_pre_ping=True)
    query_metrics = {"count": 0, "seconds": 0.0}

    @event.listens_for(engine, "before_cursor_execute")
    def _query_started(_conn, _cursor, _statement, _parameters, context, _executemany):
        context._analysis_query_started = time.monotonic()

    @event.listens_for(engine, "after_cursor_execute")
    def _query_finished(_conn, _cursor, _statement, _parameters, context, _executemany):
        query_metrics["count"] += 1
        query_metrics["seconds"] += time.monotonic() - context._analysis_query_started

    factory = sessionmaker(bind=engine)
    session = factory()
    session.info["analysis_query_metrics"] = query_metrics
    return session


async def _gather_or_cancel(*coroutines):
    """Like asyncio.gather, but a failure cancels the requests that are still pending."""
    pending = [asyncio.ensure_future(coroutine) for coroutine in coroutines]
    try:
        return await asyncio.gather(*pending)
    except BaseException:
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        raise


async def _fetch_github_details(
    gh, owner: str, name: str, *, default_branch: str, pr_numbers: list[int], shas: list[str],
    on_commit_loaded, concurrency: int = 10,
):
    """Fetch branch protection, PR details/reviews and commit details concurrently.

    At most *concurrency* detail requests are in flight; results keep input order.
    """
    slots = asyncio.Semaphore(concurrency)
    loaded = 0

    async def limited(method, *args):
        async with slots:
            return await method(owner, name, *args)

    async def commit(sha: str):
        nonlocal loaded
        detail = await limited(gh.get_commit_detail, sha)
        loaded += 1
        on_commit_loaded(loaded)
        return detail

    return await _gather_or_cancel(
        gh.get_branch_protection_status(owner, name, default_branch),
        _gather_or_cancel(*(limited(gh.get_pull_request_detail, n) for n in pr_numbers)),
        _gather_or_cancel(*(limited(gh.get_pull_request_reviews, n) for n in pr_numbers)),
        _gather_or_cancel(*(commit(sha) for sha in shas)),
    )


@celery_app.task(bind=True, max_retries=2, default_retry_delay=30)
def run_analysis_task(self, analysis_id: str, owner: str, name: str) -> dict:
    """
    Main background job: fetch commits, compute metrics, run AI analysis.

    Returns a summary dict for Celery result backend inspection.
    """
    started_at = time.monotonic()
    cpu_started_at = time.process_time()
    structlog.contextvars.bind_contextvars(
        analysis_id=analysis_id,
        task_id=getattr(self.request, "id", None) or analysis_id,
        repo=f"{owner}/{name}",
    )
    logger.info("Starting analysis task")
    session = _get_sync_session()

    try:
        # Mark IN_PROGRESS
        _update_status(session, analysis_id, AnalysisStatus.IN_PROGRESS)

        # ── Run the async pipeline in a one-shot event loop ──
        result = asyncio.run(_analyze(analysis_id, owner, name, session))

        # ── Persist results ──────────────────────────────────
        _save_results(session, analysis_id, result)
        _update_status(session, analysis_id, AnalysisStatus.COMPLETED)
        _evaluate_watchlist_alerts(session, analysis_id, owner, name)

        duration = time.monotonic() - started_at
        metrics.record_analysis(duration_seconds=duration, success=True)
        logger.info("Analysis completed", duration_seconds=round(duration, 3))
        return {"status": "completed", "analysis_id": analysis_id}

    except Exception as exc:
        logger.error("Analysis failed", error=str(exc), exc_info=True)
        retryable = isinstance(exc, ExternalServiceError)
        detail = str(exc).lower()
        retryable = retryable and not any(term in detail for term in ("not found", "authentication", "forbidden", "rejected"))
        if retryable and self.request.retries < self.max_retries:
            _set_progress(session, analysis_id, f"Retrying ({self.request.retries + 1}/{self.max_retries})")
            raise self.retry(exc=exc)

        duration = time.monotonic() - started_at
        metrics.record_analysis(duration_seconds=duration, success=False)
        user_message = _safe_error_message(exc)
        _update_status(session, analysis_id, AnalysisStatus.FAILED, user_message)
        return {"status": "failed", "analysis_id": analysis_id, "error": user_message}

    finally:
        logger.info("Analysis resource timings", elapsed_seconds=time.monotonic() - started_at,
                    process_cpu_seconds=time.process_time() - cpu_started_at,
                    process_lifetime_peak_rss_bytes=_peak_rss_bytes(),
                    database=session.info.get("analysis_query_metrics", {}))
        structlog.contextvars.clear_contextvars()
        session.close()


async def _analyze(analysis_id: str, owner: str, name: str, session: Session) -> dict:
    """
    Async pipeline:
    1. Fetch commits + details (with caching)
    2. Compute metrics
    3. AI analysis
    """
    aid = uuid.UUID(analysis_id)
    user_token: str | None = None
    if hasattr(session, "get"):
        analysis_row = session.get(AnalysisModel, aid)
        if analysis_row and analysis_row.user_id:
            user_row = session.get(UserModel, analysis_row.user_id)
            if user_row:
                user_token = decrypt_github_token(user_row.encrypted_github_token)

    gh_raw = GitHubClient(token=user_token) if user_token else GitHubClient()
    cache = RedisCache()
    try:
        gh = CachedGitHubClient(gh_raw, cache)
        return await _run_pipeline(analysis_id, owner, name, session, aid, gh_raw, gh)
    finally:
        await gh_raw.aclose()
        await cache.close()


async def _run_pipeline(
    analysis_id: str, owner: str, name: str, session: Session, aid, gh_raw, gh
) -> dict:
    gemini = GeminiClient()

    _set_progress(session, analysis_id, "Fetching GitHub data")
    # ── Step 1: Fetch data ───────────────────────────────────────────────
    github_started = time.monotonic()
    repo_data, commits_list, languages_raw, readme, file_paths, pulls, issues, releases, workflow_runs = await asyncio.gather(
        gh.get_repository(owner, name),
        gh.get_commits(owner, name, max_pages=5),
        gh.get_languages(owner, name),
        gh.get_readme(owner, name),
        gh.get_repo_tree(owner, name),
        gh.get_pull_requests(owner, name),
        gh.get_issues(owner, name),
        gh.get_releases(owner, name),
        gh.get_workflow_runs(owner, name),
    )
    default_branch = repo_data.get("default_branch", "main") if isinstance(repo_data, dict) else "main"
    # Sample PR details & reviews for up to 10 most recent PRs to keep API budget bounded.
    pr_numbers = [p["number"] for p in pulls[:10] if isinstance(p, dict) and p.get("number")]
    if not hasattr(gh, "get_pull_request_detail"):
        pr_numbers = []
    shas = [c.get("sha", "") for c in commits_list[:100] if c.get("sha")]

    def report(done: int) -> None:
        if done % 10 == 0 or done == len(shas):
            _set_progress(session, analysis_id, f"Loading commit details ({done}/{len(shas)})")

    branch_protection, detail_results, review_results, commit_details = await _fetch_github_details(
        gh, owner, name,
        default_branch=default_branch, pr_numbers=pr_numbers, shas=shas, on_commit_loaded=report,
    )
    pr_details = [d for d in detail_results if isinstance(d, dict)]
    pr_reviews = {n: r for n, r in zip(pr_numbers, review_results) if isinstance(r, list)}
    commit_entities: list[CommitStats] = [gh_raw.parse_commit(detail, aid) for detail in commit_details]

    logger.info("GitHub fetch phase completed", elapsed_seconds=time.monotonic() - github_started)

    _set_progress(session, analysis_id, "Calculating repository metrics")
    # ── Step 2: Compute metrics ──────────────────────────────────────────
    additions, deletions = compute_code_churn(commit_entities)
    contributors = aggregate_contributors(commit_entities, aid)

    total_bytes = sum(languages_raw.values()) or 1
    language_distribution = {
        lang: round(bytes_ / total_bytes * 100, 2) for lang, bytes_ in languages_raw.items()
    }

    metrics = {
        "total_commits": len(commit_entities),
        "avg_commit_size": compute_avg_commit_size(commit_entities),
        "commits_per_day": compute_commits_per_day(commit_entities),
        "commits_per_month": compute_commits_per_month(commit_entities),
        "code_churn_additions": additions,
        "code_churn_deletions": deletions,
        "avg_time_between_commits_hours": compute_avg_time_between_commits(commit_entities),
        "bus_factor": calculate_bus_factor(contributors),
        "language_distribution": language_distribution,
    }
    latest_commit_at = max((item.committed_at for item in commit_entities), default=None)
    tree_started = time.monotonic()
    health_score, health_breakdown, health_findings, health_coverage = calculate_repository_health(
        commits_per_month=metrics["commits_per_month"],
        sampled_commit_count=len(commit_entities),
        bus_factor=metrics["bus_factor"],
        contributor_count=len(contributors),
        readme_score=None,
        file_paths=file_paths,
        latest_commit_at=latest_commit_at,
    )
    logger.info("Tree health calculation completed", elapsed_seconds=time.monotonic() - tree_started)

    # ── Step 3: AI analysis — single consolidated call (1 API request) ──
    ai_results = {
        "ai_summary": None,
        "readme_quality_score": None,
        "readme_quality_feedback": None,
        "detected_tech_stack": [],
        "architecture_analysis": None,
        "ai_metadata": {"status": "unavailable"},
    }
    _set_progress(session, analysis_id, "Generating AI insights")
    ai_started = time.monotonic()
    ai_seconds = None
    try:
        ai_results = await gemini.analyze_repository(
            f"{owner}/{name}", None, language_distribution, file_paths or [], readme
        )
        ai_seconds = time.monotonic() - ai_started
        tree_started = time.monotonic()
        health_score, health_breakdown, health_findings, health_coverage = calculate_repository_health(
            commits_per_month=metrics["commits_per_month"],
            sampled_commit_count=len(commit_entities),
            bus_factor=metrics["bus_factor"],
            contributor_count=len(contributors),
            readme_score=ai_results.get("readme_quality_score"),
            file_paths=file_paths,
            latest_commit_at=latest_commit_at,
        )
        logger.info("Tree health recalculation completed", elapsed_seconds=time.monotonic() - tree_started)
    except Exception as ai_err:
        logger.warning("AI analysis skipped (non-fatal)", error=str(ai_err))
        ai_results["ai_metadata"] = {"status": "unavailable", "reason": "AI provider unavailable"}
    finally:
        logger.info("AI phase completed", elapsed_seconds=ai_seconds if ai_seconds is not None else time.monotonic() - ai_started)

    signals_started = time.monotonic()
    extended_signals = {
        "pull_requests": compute_pr_metrics(pulls, pr_details=pr_details, pr_reviews=pr_reviews or None),
        "issues": compute_issue_metrics(issues),
        "releases": compute_release_metrics(releases, file_paths=file_paths),
        "ci": compute_ci_signals(workflow_runs, file_paths),
        "governance": compute_governance_signals(repo_data if isinstance(repo_data, dict) else {}, file_paths, branch_protection),
        "security_hygiene": compute_security_hygiene(file_paths),
        "activity_windows": compute_activity_windows(commit_entities),
        "data_refreshed_at": datetime.now(timezone.utc).isoformat(),
    }
    logger.info("Extended signals calculation completed", elapsed_seconds=time.monotonic() - signals_started)

    return {
        **metrics,
        **ai_results,
        "health_score": health_score,
        "health_coverage": health_coverage,
        "health_breakdown": health_breakdown,
        "health_findings": health_findings,
        "extended_signals": extended_signals,
        "commit_entities": commit_entities,
        "contributors": contributors,
    }


# ── DB helpers (synchronous, for Celery worker) ─────────────────────────────


def _update_status(
    session: Session, analysis_id: str, status: AnalysisStatus,
    error_message: str | None = None,
) -> None:
    analysis = session.get(AnalysisModel, uuid.UUID(analysis_id))
    if analysis:
        analysis.status = status.value
        if error_message:
            analysis.error_message = error_message
        if status == AnalysisStatus.COMPLETED:
            analysis.completed_at = datetime.utcnow()
            analysis.progress_stage = "Completed"
        elif status == AnalysisStatus.FAILED:
            analysis.progress_stage = "Failed"
        session.commit()


def _set_progress(session: Session, analysis_id: str, stage: str) -> None:
    analysis = session.get(AnalysisModel, uuid.UUID(analysis_id))
    if analysis:
        analysis.progress_stage = stage
        session.commit()


def _save_results(session: Session, analysis_id: str, result: dict) -> None:
    aid = uuid.UUID(analysis_id)
    analysis = session.get(AnalysisModel, aid)
    if not analysis:
        return

    # Metrics
    analysis.total_commits = result["total_commits"]
    analysis.avg_commit_size = result["avg_commit_size"]
    analysis.commits_per_day = result["commits_per_day"]
    analysis.commits_per_month = result["commits_per_month"]
    analysis.code_churn_additions = result["code_churn_additions"]
    analysis.code_churn_deletions = result["code_churn_deletions"]
    analysis.avg_time_between_commits_hours = result["avg_time_between_commits_hours"]
    analysis.bus_factor = result["bus_factor"]
    analysis.language_distribution = result["language_distribution"]
    analysis.health_score = result["health_score"]
    analysis.health_coverage = result["health_coverage"]
    analysis.health_breakdown = result["health_breakdown"]
    analysis.health_findings = result["health_findings"]
    analysis.extended_signals = result.get("extended_signals", {})

    # AI
    analysis.ai_summary = result["ai_summary"]
    analysis.readme_quality_score = result["readme_quality_score"]
    analysis.readme_quality_feedback = result["readme_quality_feedback"]
    analysis.detected_tech_stack = result["detected_tech_stack"]
    analysis.architecture_analysis = result["architecture_analysis"]
    analysis.ai_metadata = result.get("ai_metadata", {})

    # Commit stats and contributors are replaced, never appended on reruns.
    session.execute(delete(CommitStatsModel).where(CommitStatsModel.analysis_id == aid))
    session.execute(delete(ContributorModel).where(ContributorModel.analysis_id == aid))
    for c in result.get("commit_entities", []):
        model = CommitStatsModel(
            id=c.id, analysis_id=aid, sha=c.sha,
            author_name=c.author_name, author_email=c.author_email,
            message=c.message, additions=c.additions, deletions=c.deletions,
            files_changed=c.files_changed, committed_at=c.committed_at,
        )
        session.add(model)

    # Contributors
    for contrib in result.get("contributors", []):
        model = ContributorModel(
            id=contrib.id, analysis_id=aid, username=contrib.username,
            avatar_url=contrib.avatar_url, total_commits=contrib.total_commits,
            additions=contrib.additions, deletions=contrib.deletions,
            first_commit_at=contrib.first_commit_at,
            last_commit_at=contrib.last_commit_at,
        )
        session.add(model)

    session.commit()


def _evaluate_watchlist_alerts(session: Session, analysis_id: str, owner: str, name: str) -> None:
    """Compare completed scan against previous completed scan for watched repos and notify."""
    aid = uuid.UUID(analysis_id)
    current = session.get(AnalysisModel, aid)
    if not current:
        return

    watch = session.execute(
        select(WatchlistModel).where(WatchlistModel.repository_id == current.repository_id)
    ).scalar_one_or_none()
    if not watch:
        return

    previous = session.execute(
        select(AnalysisModel)
        .where(
            AnalysisModel.repository_id == current.repository_id,
            AnalysisModel.status == "completed",
            AnalysisModel.id != aid,
        )
        .order_by(AnalysisModel.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    alerts: list[dict[str, str]] = []
    if previous:
        alerts = detect_watchlist_alerts(
            {
                "health_score": previous.health_score,
                "bus_factor": previous.bus_factor,
                "extended_signals": previous.extended_signals,
            },
            {
                "health_score": current.health_score,
                "bus_factor": current.bus_factor,
                "extended_signals": current.extended_signals,
            },
        )

    watch.last_analysis_id = aid
    watch.last_alerts = alerts
    session.commit()

    if alerts and watch.webhook_url and watch.webhook_url.startswith("https://"):
        lines = "\n".join(f"- [{a['severity'].upper()}] {a['title']}: {a['detail']}" for a in alerts)
        score_label = current.health_score if current.health_score is not None else "N/A"
        payload = {
            "text": f"RepoPulse alert for {owner}/{name} (Health: {score_label}):\n{lines}",
            "repository": f"{owner}/{name}",
            "analysis_id": analysis_id,
            "alerts": alerts,
        }
        try:
            httpx.post(watch.webhook_url, json=payload, timeout=5.0)
        except Exception as exc:
            logger.warning("Watchlist webhook delivery failed", error=str(exc))


@celery_app.task(name="app.infrastructure.jobs.tasks.process_watchlist_scans")
def process_watchlist_scans() -> dict:
    """Periodic Celery Beat task: enqueue re-scans for due watchlist repositories."""
    session = _get_sync_session()
    dispatched = 0
    try:
        now = datetime.now(timezone.utc)
        due_rows = session.execute(
            select(WatchlistModel, RepositoryModel)
            .join(RepositoryModel, WatchlistModel.repository_id == RepositoryModel.id)
            .where(WatchlistModel.is_active.is_(True), WatchlistModel.next_check_at <= now)
        ).all()

        for watch, repo in due_rows:
            analysis = AnalysisModel(
                repository_id=repo.id,
                user_id=watch.user_id,
                status="pending",
                progress_stage="queued",
            )
            session.add(analysis)
            session.flush()
            run_analysis_task.apply_async(
                args=(str(analysis.id), repo.owner, repo.name),
                task_id=str(analysis.id),
            )
            watch.last_checked_at = now
            watch.next_check_at = now + timedelta(days=1 if watch.cadence == "daily" else 7)
            dispatched += 1

        session.commit()
        return {"dispatched": dispatched}
    finally:
        session.close()
