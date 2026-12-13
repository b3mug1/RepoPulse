# Verification with low waste

## Testing pyramid for agent work
1. Syntax / type / compilation check for touched code.
2. Direct regression test for affected behavior.
3. Nearby module tests.
4. Integration and full suite when warranted by change scope or repository requirements.

Never treat focused tests as proof that unrelated code is sound. For security, concurrency, database migrations, API contracts, and shared utilities, broaden verification deliberately.

## Failure handling
- Preserve failing command, exit status, and essential error lines.
- Diagnose first distinct failure; distinguish pre-existing vs introduced failures when possible.
- Rerun only after changing code, environment, or hypothesis.
- When test output is massive, save full output to a local file and inspect selected sections. Do not conceal errors by piping only to `head` and losing exit status.

## Safe capture example
```bash
set -o pipefail
pytest tests/test_example.py -q > /tmp/agent-test.log 2>&1
status=$?
tail -n 80 /tmp/agent-test.log
exit "$status"
```

## Completion report
State actual command and outcome. Explicitly mention tests skipped, failures, and limitations.
