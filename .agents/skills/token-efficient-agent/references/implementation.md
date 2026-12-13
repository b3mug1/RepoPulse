# Implementation and debugging

## Minimal-change algorithm
- Identify exact behavior, inputs, outputs, constraints, and affected boundaries.
- Prefer a small patch to existing modules over creating a new architecture.
- Check for nearby patterns before adding utilities.
- Use code edits rather than pasting entire files into conversation.
- Avoid formatting unrelated files; format touched regions or files as project conventions allow.
- Avoid speculative improvements not required for the task.

## Debugging
1. Capture minimal reproduction, actual vs expected result.
2. Inspect the stack trace and first relevant failure, not the entire log.
3. Form a falsifiable hypothesis.
4. Inspect exact call path and state transitions.
5. Patch root cause, add regression coverage, rerun reproduction.
6. If hypothesis fails, update it; do not repeat same exploration.

## Python / FastAPI
- Start at route, dependency, service, persistence, test path.
- Validate auth, async boundaries, transaction semantics, schema and migration impact.
- Use focused `pytest path/to/test.py::test_name -q` when appropriate.

## Rust
- Identify crate/workspace and relevant module, trait, and ownership boundary.
- Prefer `cargo check -p crate` before broad build if applicable; run targeted tests.
- Avoid translating Python line-for-line; benchmark before optimizing hotspots.

## Rust + Python migration
- Profile first; identify bottleneck and FFI overhead.
- Prefer replacing isolated CPU-bound kernels, not entire services without evidence.
- Preserve behavior and error contracts; test cross-language boundary.
- Benchmark end-to-end throughput and latency, including serialization overhead.

## Change summaries
Summarize intent and changed surfaces. Do not paste full diff unless user requests it.
