"""Connection reuse and request concurrency for the GitHub fetch phase."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from app.infrastructure.external.github_client import GitHubClient
from app.infrastructure.jobs.tasks import _fetch_github_details


@pytest.mark.asyncio
async def test_client_reuses_one_http_client_until_closed(monkeypatch):
    created: list[httpx.AsyncClient] = []
    real_client = httpx.AsyncClient

    def factory(**kwargs):
        transport = httpx.MockTransport(lambda _request: httpx.Response(200, json={}))
        created.append(real_client(transport=transport, **kwargs))
        return created[-1]

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    client = GitHubClient(token="dummy")

    await client.get_repository("acme", "demo")
    await client.get_languages("acme", "demo")

    assert len(created) == 1
    assert not created[0].is_closed
    await client.aclose()
    assert created[0].is_closed


class _SlowGH:
    """Every request takes one short tick, except the ones listed in *slow*."""

    def __init__(self, *, slow: dict[str, asyncio.Event] | None = None, fail: str = ""):
        self.slow = slow or {}
        self.fail = fail
        self.in_flight = 0
        self.peak = 0
        self.started: list[str] = []

    async def _call(self, label, value):
        self.started.append(label)
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        try:
            if label == self.fail:
                raise RuntimeError("boom")
            if label in self.slow:
                await self.slow[label].wait()
            else:
                await asyncio.sleep(0.001)
            return value
        finally:
            self.in_flight -= 1

    async def get_commit_detail(self, _o, _n, sha):
        return await self._call(sha, {"sha": sha})

    async def get_pull_request_detail(self, _o, _n, number):
        return await self._call(f"pr{number}", {"number": number})

    async def get_pull_request_reviews(self, _o, _n, number):
        return await self._call(f"review{number}", [number])

    async def get_branch_protection_status(self, _o, _n, _b):
        return await self._call("branch", "protected")


def _fetch(gh, shas, progress=None):
    return _fetch_github_details(
        gh, "acme", "demo",
        default_branch="main", pr_numbers=[1, 2], shas=shas,
        on_commit_loaded=progress or (lambda _done: None),
    )


@pytest.mark.asyncio
async def test_details_are_fetched_at_most_ten_at_a_time_and_keep_order():
    gh = _SlowGH()
    shas = [f"c{i}" for i in range(35)]
    done: list[int] = []

    branch, pr_details, pr_reviews, commits = await _fetch(gh, shas, done.append)

    assert gh.peak <= 11  # 10 detail requests plus the branch check
    assert branch == "protected"
    assert [item["number"] for item in pr_details] == [1, 2]
    assert pr_reviews == [[1], [2]]
    assert [item["sha"] for item in commits] == shas
    assert done == list(range(1, 36))


@pytest.mark.asyncio
async def test_one_slow_commit_does_not_hold_back_the_others():
    release = asyncio.Event()
    gh = _SlowGH(slow={"c0": release})
    fetch = asyncio.create_task(_fetch(gh, [f"c{i}" for i in range(25)]))

    await asyncio.sleep(0.2)
    assert "c24" in gh.started

    release.set()
    await fetch


@pytest.mark.asyncio
async def test_failure_stops_the_remaining_requests():
    gh = _SlowGH(fail="c3")

    with pytest.raises(RuntimeError, match="boom"):
        await _fetch(gh, [f"c{i}" for i in range(50)])

    started = len(gh.started)
    await asyncio.sleep(0.05)
    assert len(gh.started) == started
    assert gh.in_flight == 0
