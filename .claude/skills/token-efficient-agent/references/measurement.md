# Measure rather than assume

## Benchmark protocol
Use comparable tasks, same model/settings, similar starting context, and consistent repository state. Track:
- input tokens, output tokens, cached tokens if exposed;
- number of tool calls, files opened, duplicate reads;
- elapsed time, tests passed, regressions, retries;
- task quality and human corrections.

## Metrics
Token reduction = (baseline total - optimized total) / baseline total × 100%. Separate cache discounts from actual token-count reductions. Track both cost and tokens when provider reports them.

## Failure modes
- Too much instruction text increases baseline context.
- Aggressive truncation hides failures and causes retries.
- Excessive subagents multiply context.
- Compaction drops crucial details.
- Skipping tests saves tokens short term but creates costly regressions.

Tune based on real measurements, not promised percentages.
