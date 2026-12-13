# Bug report: pre-init hooking raises `NameError: name 'token' is not defined`

## What happens

The pre-init hook tests for components fail. Running the three pre-init hooking tests in
`test/core/component/test_component.py` produces:

```
FAILED test/core/component/test_component.py::test_pre_init_hooking - NameError: name 'token' is not defined. Did you forget to import 'token'
FAILED test/core/component/test_component.py::test_pre_init_hooking_variadic_positional_args - NameError: name 'token' is not defined. Did you forget to import 'token'
FAILED test/core/component/test_component.py::test_pre_init_hooking_variadic_kwargs - NameError: name 'token' is not defined. Did you forget to import 'token'
```

Each failure is a `NameError` raised while leaving a `with` block in the test body: the
traceback passes through `contextlib`'s `__exit__` before surfacing the message above. The
same tests' output also shows all 23 other tests in `test/core/component/test_component.py`
passing, so the failure is specific to pre-init hooking and not to component declaration,
input/output typing, or `run`/`async_run` handling in general.

The message implies the code path being exercised refers to a name `token` that does not
exist in the scope where it is used. Using pre-init hooks therefore breaks before the tests
can verify the hook behaviour.

## What was expected

Components that use a pre-init hook should initialize and run successfully, including when
the hook is used alongside variadic positional arguments or variadic keyword arguments. The
three pre-init hooking tests are expected to pass; instead they all error out with the
`NameError` above. No exception should escape from the context manager used in the test.

## How to reproduce

From a clean checkout of the repository, run the three failing tests with pytest:

```
pytest test/core/component/test_component.py::test_pre_init_hooking \
       test/core/component/test_component.py::test_pre_init_hooking_variadic_kwargs \
       test/core/component/test_component.py::test_pre_init_hooking_variadic_positional_args
```

All three fail with `NameError: name 'token' is not defined. Did you forget to import
'token'`, reported from `contextlib`'s `__exit__`. Running the whole file
(`pytest test/core/component/test_component.py`) shows the same three failures and the
remaining tests passing.

## Notes

- The failure is deterministic and reproduced on every run.
- It occurs with Python 3.12.
- Only the pre-init hooking tests are affected; other component tests, including those for
  variadic handling outside pre-init hooks, pass.
