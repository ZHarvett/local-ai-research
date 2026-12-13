# Bug report: comparison aggregates and deltas come back as `None`

## What happens

Running the comparison test module fails five tests. In every case, a computed numeric
value that the test expects to be a real number is `None` instead. There is no exception
or traceback from the code under test; the assertions simply receive `None`.

Verbatim failure output:

```
_______ TestCompareEndpoint.test_valid_request_returns_periods_and_delta _______
E   assert None == 3.1

___________________ TestAggregatePeriod.test_single_snapshot ___________________
E   assert None == 3.1

_____________ TestAggregatePeriod.test_multiple_snapshots_averages _____________
E   assert None == 3.65 ± 3.6e-06
E     comparison failed
E     Obtained: None
E     Expected: 3.65 ± 3.6e-06

_______________ TestAggregatePeriod.test_compare_periods_helper ________________
E   assert None == 3.1

______________________ TestComputeDelta.test_basic_delta _______________________
E   assert None == 1.1 ± 1.1e-06
E     comparison failed
E     Obtained: None
E     Expected: 1.1 ± 1.1e-06
```

The affected tests are:

- `tests/test_comparison_module.py::TestCompareEndpoint::test_valid_request_returns_periods_and_delta`
- `tests/test_comparison_module.py::TestAggregatePeriod::test_single_snapshot`
- `tests/test_comparison_module.py::TestAggregatePeriod::test_multiple_snapshots_averages`
- `tests/test_comparison_module.py::TestAggregatePeriod::test_compare_periods_helper`
- `tests/test_comparison_module.py::TestComputeDelta::test_basic_delta`

The scope is narrow: tests that drive a valid comparison request and assert on the
numeric aggregate/delta are the ones failing. In the same run, the endpoint tests for
missing/partial parameters returning 400, empty periods returning zero snapshots, the
delta verdict labels, timeseries and health-distribution content all pass, and the
delta tests for empty periods also pass. So the failure is specifically in producing a
numeric aggregate from non-empty snapshots and in producing a numeric delta between two
non-empty periods.

## What was expected

- Aggregating a single snapshot should yield the snapshot's measured value (3.1 in the
  test's data).
- Averaging multiple snapshots should yield the numeric average (3.65, within
  `3.6e-06`).
- The period-comparison helper should yield the aggregated value (3.1).
- Computing the delta between the two periods should yield a numeric difference
  (1.1, within `1.1e-06`).
- A valid comparison request to the endpoint should return the two periods with their
  aggregate values plus the delta, rather than empty/null aggregate fields.

In other words, valid, non-empty input should produce numbers; `None` is wrong here.

## How to reproduce

From the repository root, run:

```bash
pytest tests/test_comparison_module.py
```

or the individual failing node IDs, for example:

```bash
pytest "tests/test_comparison_module.py::TestAggregatePeriod::test_single_snapshot"
pytest "tests/test_comparison_module.py::TestComputeDelta::test_basic_delta"
```

The five tests listed above fail with `assert None == <expected number>` (or the
`pytest.approx` comparison-failed form) while the remaining tests in the module pass.
