# AIX machines are detected as macOS

## What happens

When Conan's profile detection runs on an AIX host, the operating system is reported as `Macos` instead of `AIX`. This happens for both 32-bit and 64-bit PowerPC AIX systems, including the `powerpc` and `rs6000` machine types and AIX releases 7.1 and 4.2.1. The affected unit tests fail on the OS assertion, so the auto-generated profile and any settings derived from it get macOS values. On these same inputs, the expected architecture is `ppc32` or `ppc64`.

## What was expected

Detection should identify the host as `AIX` on these platforms, and report the matching PowerPC architecture (`ppc32` for 32-bit, `ppc64` for 64-bit), rather than falling back to macOS.

## How to reproduce

Either run the AIX detection unit tests in the repository:

```
pytest test/unittests/util/detect_test.py -k test_detect_aix
```

or, on an AIX machine, run Conan's profile detection:

```
conan profile detect
```

and inspect the detected `os` value in the generated profile. In both cases the detected OS comes out as `Macos` while the AIX-specific expectation is `AIX`.

The failing configurations are:

- `powerpc`, 64-bit, AIX 7.1.0.0 (expected `ppc64`)
- `powerpc`, 32-bit, AIX 7.1.0.0 (expected `ppc32`)
- `rs6000`, no release value, AIX 4.2.1.0 (expected `ppc32`)

## Error

```
AssertionError: assert 'AIX' == 'Macos'
  - Macos
  + AIX
```

```
FAILED test/unittests/util/detect_test.py::TestDetect::test_detect_aix[powerpc-64-7.1.0.0-ppc64]
FAILED test/unittests/util/detect_test.py::TestDetect::test_detect_aix[powerpc-32-7.1.0.0-ppc32]
FAILED test/unittests/util/detect_test.py::TestDetect::test_detect_aix[rs6000-None-4.2.1.0-ppc32]
```

All other tests in the same detection suite pass, including the remaining architecture and compiler-version cases.

## Impact

AIX users cannot rely on auto-detected profiles: their machine is treated as a macOS host, so the wrong OS and related settings end up in profiles and binary package metadata, and builds/CI on AIX produce incorrect configuration.
