# Benchmarks

## NFR-3 analysis benchmark

NFR-3 targets a 2-port, 2048-point analysis in roughly 50–200 ms on a
mid-range CPU. This is a reproducible local benchmark, **not a CI gate**.

```bash
uv run python benchmarks/analysis_benchmark.py --points 2048 --repeats 5
uv run python benchmarks/analysis_benchmark.py --backend abcd --json
```

The script synthesizes a 5-pole Chebyshev-I low-pass, runs one warm-up and then
reports min/median/max wall-clock time for each backend. Example result on the
development machine (2026-12-10):

```text
NFR-3 target: ~50–200 ms (order 5, 2048 points)
abcd : min     1.17 ms  median     1.19 ms  max     1.22 ms
skrf : min     3.24 ms  median     3.26 ms  max     3.38 ms
```

Results depend on CPU, Python build and scikit-rf version. Record the machine
and command when comparing runs.
