# Comparison period aggregation is off by one

## What happens

When the comparison module aggregates a period's metrics, the returned aggregate is consistently one unit higher than it should be. With a single snapshot the result is 101 instead of 100, and when averaging multiple snapshots the result is 301 instead of 300.

The failure is visible in the comparison module test suite. Two tests in the `TestAggregatePeriod` class fail:

- `tests/test_comparison_module.py::TestAggregatePeriod::test_single_snapshot`
- `tests/test_comparison_module.py::TestAggregatePeriod::test_multiple_snapshots_averages`

The reported assertion failures are:

```
E   assert 101 == 100
E   assert 301 == 300
```

The error is not a crash or a missing value: the aggregate is computed, but its numeric result is wrong by exactly one. It happens for both the single-snapshot case and the multi-snapshot average case, so it affects period aggregation generally and not just one input shape.

Every other test in `tests/test_comparison_module.py` passes, including the empty-period tests, the delta tests, the health-distribution tests, and the comparison endpoint tests. So the bug is confined to how a period's aggregate is calculated when snapshots are present.

## What was expected

Aggregating a period should produce the aggregate value implied by its snapshots, with no extra increment. A single-snapshot period expected to aggregate to 100 should return 100, and a multi-snapshot period expected to average to 300 should return 300. The values should be exact, not off by one in either direction.

## How to reproduce

1. Check out the repository and install its development/test dependencies.
2. Run the two failing tests:

```
pytest -v \
  tests/test_comparison_module.py::TestAggregatePeriod::test_single_snapshot \
  tests/test_comparison_module.py::TestAggregatePeriod::test_multiple_snapshots_averages
```

Both tests fail with the assertions shown above (`101 == 100` and `301 == 300`). Running the whole `tests/test_comparison_module.py` file reproduces the same two failures while all other tests in that file pass.
