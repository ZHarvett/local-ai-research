# DataFrame construction from object-dtype ndarrays of datetimelike scalars fails

## What happens

When a `DataFrame` is constructed directly from a NumPy array with `dtype=object` whose entries are pandas scalar objects, the constructor does not produce the expected frame for two kinds of input:

- a one-dimensional object array of timezone-aware `Timestamp` values;
- a two-dimensional object array of `Period` values (and the corresponding `Interval` case).

The test suite reports both as failures at the end of the run:

```
FAILED pandas/tests/frame/test_constructors.py::TestDataFrameConstructors::test_from_2d_object_array_of_periods_or_intervals
FAILED pandas/tests/frame/test_constructors.py::TestDataFrameConstructorWithDatetimeTZ::test_from_tzaware_object_array
```

Everything else exercised in the same run passes (including `test_from_tzaware_mixed_object_array`, `test_construction_from_ndarray_datetimelike`, the `test_dict_nocopy` matrix and the scalar-construction tests), so the problem is confined to constructing a frame directly from an object-dtype ndarray of these scalar types.

## Expected behavior

`pandas.DataFrame` should accept an object-dtype ndarray whose entries are timezone-aware `Timestamp`, `Period` or `Interval` objects and build a frame whose columns carry the pandas dtype corresponding to those objects — a timezone-aware datetime dtype for the timestamps, period dtype for periods, interval dtype for intervals — with the element values unchanged. The result should be consistent with constructing the same data through the other accepted constructor inputs.

## Actual behavior

The two cases above fail: the frame produced by the direct object-ndarray construction path does not end up with the expected per-column dtype and contents. Callers that assemble column data as NumPy object arrays therefore do not get back the datetimelike columns they supplied.

## How to reproduce

1. Check out the repository at the revision under test and install the test dependencies.
2. Run the two failing nodes:

```
python -m pytest \
  "pandas/tests/frame/test_constructors.py::TestDataFrameConstructors::test_from_2d_object_array_of_periods_or_intervals" \
  "pandas/tests/frame/test_constructors.py::TestDataFrameConstructorWithDatetimeTZ::test_from_tzaware_object_array"
```

3. Both tests fail; pytest prints the two `FAILED` lines shown above.

In application code the same failure is reached by:

- building a NumPy array of `dtype=object` containing timezone-aware `Timestamp` objects and passing it to `DataFrame`;
- building a two-dimensional NumPy array of `dtype=object` containing `Period` objects (or `Interval` objects) and passing it to `DataFrame`.

## Additional context

The tests encode the expected behavior; no repository code has been changed to work around the failure, and no custom configuration is needed to observe it.
