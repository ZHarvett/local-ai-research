# Pre-init hooks fail for components whose `__init__` uses variadic arguments

## What happens

Registering a pre-init hook on a component should let the hook run before the
component is initialised. Instead, several pre-init hook scenarios now fail.

Running the component tests:

```
pytest test/core/component/test_component.py::test_pre_init_hooking
pytest test/core/component/test_component.py::test_pre_init_hooking_variadic_kwargs
pytest test/core/component/test_component.py::test_pre_init_hooking_variadic_positional_args
```

produces:

```
test/core/component/test_component.py:480: in test_pre_init_hooking
E   haystack.core.errors.ComponentError: Pre-init hooks do not support components with variadic positional args in their init method

test/core/component/test_component.py:522: in test_pre_init_hooking_variadic_positional_args
E   AssertionError

test/core/component/test_component.py:544: in test_pre_init_hooking_variadic_kwargs
E   haystack.core.errors.ComponentError: Pre-init hooks do not support components with variadic positional args in their init method
```

The rest of the component test module still passes, so the failure is confined
to the pre-init hook behaviour.

## What was expected

Pre-init hooks should work for components whose `__init__` accepts arguments
normally, including components that declare variadic positional arguments
(`*args`) or variadic keyword arguments (`**kwargs`). Running a hook should not
raise `ComponentError`, and the hook should actually be invoked before the
component is initialised. In the variadic-positional-args case the test's
assertions should pass rather than fail with a bare `AssertionError`.

## How to reproduce

1. In the Haystack repository, run the three tests above, or simply:

   ```
   pytest test/core/component/test_component.py -k pre_init_hooking
   ```

2. Observe that all three selected tests fail: two with
   `ComponentError: Pre-init hooks do not support components with variadic
   positional args in their init method`, and one with `AssertionError`.

Expected result: all three tests pass, with pre-init hooks applied to
components that use variadic positional and variadic keyword arguments in their
`__init__`.
