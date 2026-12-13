# Bug report: extended describe returns `*` instead of the requested relation list

## What happens

The dbt-databricks adapter's unit suite has two failing cases for the extended
describe behaviour:

- `tests/unit/test_adapter.py::TestDatabricksAdapter::test_describe_table_extended_2048_char_limit`
- `tests/unit/test_adapter.py::TestDatabricksAdapter::test_describe_table_extended_should_not_limit`

Both fail with the same assertion:

```
AssertionError: assert '*' == 'customers_70|customers_78|customers_23|customers_127|customers_69|customers_135|...|customers_155'
```

The produced value is a bare `*`. The expected value is the pipe-separated list of
relation names (`customers_70`, `customers_78`, `customers_23`, ..., ending at
`customers_155`). The two neighbouring extended-describe cases,
`test_describe_table_extended_should_limit` and `test_describe_table_extended_may_limit`,
pass, as does the rest of the file.

The first failing case exercises a list near the 2048-character size; the second
exercises a list that should not be limited at all. In both, the expected result is
the explicit list, and `*` is wrong.

## Expected

When the extended describe is given a long list of relations -- including a list around
the 2048-character mark and one longer than it -- it should return the explicit
pipe-separated list of those relations. It should not substitute `*`.

## Actual

The result is `*` rather than the explicit list, so anything consuming the value sees a
wildcard where it expected the specific relations.

## How to reproduce

1. Check out the repository at the failing revision.
2. In the project's test environment, run:

   ```
   pytest tests/unit/test_adapter.py::TestDatabricksAdapter::test_describe_table_extended_2048_char_limit tests/unit/test_adapter.py::TestDatabricksAdapter::test_describe_table_extended_should_not_limit
   ```

3. Both tests fail with the assertion shown above; the other unit tests in
   `tests/unit/test_adapter.py` pass.

## Notes

- The expected text in the failure output is very long and pytest truncates it; re-run
  with `-vv` to see the full string if needed.
- The warning output about deprecated Pydantic usage and the thrift `warn` deprecation
  is unrelated to the failure.
