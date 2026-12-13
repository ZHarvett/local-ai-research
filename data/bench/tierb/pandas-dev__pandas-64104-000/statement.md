# `DataFrame.from_records` fails with `ValueError: len(arrays) must match len(columns)`

## Summary

Many common `DataFrame.from_records` input forms now raise an unexpected `ValueError`,
and simply collecting the existing constructor test module fails with the same error.
The error is:

```
ValueError: len(arrays) must match len(columns)
```

It is raised while pandas builds the result `DataFrame`, but the inputs involved have a
consistent number of columns: the error is not caused by malformed user data.

## What happens

Running the constructor test suite reports a large number of failures, all with the same
message. Failing cases in `pandas/tests/frame/constructors/test_from_records.py` include:

- `test_from_records_dt64tz_frame`
- `test_from_records_with_datetimes`
- `test_from_records_sequencelike_empty`
- `test_from_records_sequencelike_empty_index`
- `test_from_records_dictlike`
- `test_from_records_non_tuple`
- `test_from_records_len0_with_columns`
- `test_from_records_series_list_dict`
- `test_from_records_series_categorical_index`
- `test_frame_from_records_utc`
- `test_from_records_to_records`
- `test_from_records_nones`
- `test_from_records_iterator`
- `test_from_records_tuples_generator`
- `test_from_records_lists_generator`
- `test_from_records_columns_not_modified`
- `test_from_records_decimal`
- `test_from_records_duplicates`
- `test_from_records_set_index_name`
- `test_from_records_misc_brokenness`
- `test_from_records_misc_brokenness2`
- `test_from_records_misc_brokenness3`
- `test_from_records_empty`
- `test_from_records_empty_with_nonempty_fields_gh3682`
- `test_from_records_empty2`
- `test_from_records_structured_array`
- `test_from_records_empty_iterator_with_preserve_columns`

Many of these are raised directly from `DataFrame.from_records` (for example, in
`test_from_records_sequencelike_empty`, `test_from_records_dictlike`,
`test_from_records_iterator`, `test_from_records_structured_array`, and the empty-input
cases). Others are raised while a `DataFrame` is constructed with the records-derived
data, for example in `test_from_records_dt64tz_frame`,
`test_from_records_with_datetimes`, `test_from_records_series_list_dict`,
`test_from_records_tuples_generator`, and `test_from_records_lists_generator`.

In addition, collecting `pandas/tests/frame/test_constructors.py` fails outright during
module import with the same `ValueError`, so the whole test module errors before any of
its tests can run:

```
ERROR collecting pandas/tests/frame/test_constructors.py
E   ValueError: len(arrays) must match len(columns)
```

The failure occurs for varied and previously supported inputs: record sequences,
generators, dict-like inputs, empty record sets with declared columns, timezone-aware
datetimes, decimals, duplicate columns, structured arrays, and inputs that must preserve
the caller's column labels.

## Expected behavior

`DataFrame.from_records` should continue to accept all of these input forms, return a
`DataFrame` with the requested columns, and not modify the caller's column labels.
The tests above should pass, and `pandas/tests/frame/test_constructors.py` should import
and collect without error.

## How to reproduce

Run the affected tests from a checkout of this repository:

```
pytest pandas/tests/frame/constructors/test_from_records.py
```

Or run a single representative case:

```
pytest "pandas/tests/frame/constructors/test_from_records.py::TestFromRecords::test_from_records_dictlike"
```

To see the collection failure as well:

```
pytest pandas/tests/frame/constructors/test_from_records.py pandas/tests/frame/test_constructors.py
```

## Notes

`test_from_records_sequencelike` is marked XFAIL for an unrelated dtype-checking issue and
is not part of this failure.
