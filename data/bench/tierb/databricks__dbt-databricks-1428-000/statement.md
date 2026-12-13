# Bug: extended table description mishandles the 2048-character column-list limit

## Summary

`describe_table_extended` produces the wrong column-list value when describing
tables whose explicit column list is long enough to hit the 2048-character
limit. For a long list it returns the full pipe-separated list of column names
where `*` is expected. Conversely, in the "may limit" case with a short list,
it returns `*` where the explicit list is expected.

Three tests in the adapter unit suite fail:

- `test_describe_table_extended_2048_char_limit`
- `test_describe_table_extended_should_limit`
- `test_describe_table_extended_may_limit`

The related `test_describe_table_extended_should_not_limit` still passes.

## Environment

- dbt-databricks test suite, Python 3.13
- pytest

## Steps to reproduce

Run the extended-describe tests in the adapter unit suite:

```bash
pytest tests/unit/test_adapter.py -k "describe_table_extended"
```

## Actual behaviour

For `test_describe_table_extended_2048_char_limit` and
`test_describe_table_extended_should_limit`, the assertion fails with the
long explicit column list on one side and `*` on the other:

```text
AssertionError: assert 'customers_27...customers_191' == '*'
```

For `test_describe_table_extended_may_limit`, the values are reversed: the
result is `*` while the explicit five-column list is expected.

```text
AssertionError: assert '*' == 'customers_27|customers_137|customers_8|customers_70|customers_91'
```

## Expected behaviour

- When the explicit column list is at the 2048-character limit (the
  `2048_char_limit` and `should_limit` scenarios), the extended description
  should use `*`.
- In the `may_limit` scenario, where a short explicit list is still
  appropriate, the description should contain that explicit list
  (`customers_27|customers_137|customers_8|customers_70|customers_91`), not
  `*`.
- The `should_not_limit` behaviour must continue to pass unchanged.
