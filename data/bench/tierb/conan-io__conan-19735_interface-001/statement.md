# AIX PowerPC machines are detected as macOS

## What happens

When Conan detects the host platform on AIX, the operating system comes back as `Macos` instead of `AIX`. The problem occurs on all three AIX variants covered by the detection tests:

- 32-bit PowerPC, AIX 7.1.0.0 (architecture `ppc32`)
- 64-bit PowerPC, AIX 7.1.0.0 (architecture `ppc64`)
- RS/6000, AIX 4.2.1.0 (architecture `ppc32`)

In each case the detected OS is `Macos`. Detection of real Darwin/macOS systems, and every other architecture case, still passes.

AIX runs on PowerPC and RS/6000 hardware, the same machine identifiers used by older Apple PowerPC systems. The OS detection is treating those machine identifiers as proof of macOS, so an AIX host is misclassified.

## What was expected

Detection should identify the OS as `AIX` whenever the running system is AIX, regardless of the PowerPC machine type:

| Machine | AIX version | Expected OS | Expected architecture |
|---|---|---|---|
| `powerpc` (32-bit) | 7.1.0.0 | `AIX` | `ppc32` |
| `powerpc` (64-bit) | 7.1.0.0 | `AIX` | `ppc64` |
| `rs6000` | 4.2.1.0 | `AIX` | `ppc32` |

Genuine macOS hosts must continue to be detected as `Macos`.

## How to reproduce

No AIX hardware is required. Simulate an AIX system using the platform values above (machine `powerpc` or `rs6000`, the corresponding bitness, and the AIX release) and run OS/architecture detection.

Equivalently, run the AIX cases of the OS-detection unit tests:

```
pytest -k test_detect_aix
```

All three cases fail. The rest of the detection suite passes.

## Error

```
AssertionError: assert 'AIX' == 'Macos'
  - Macos
  + AIX
```

The test expects `AIX`; detection returns `Macos`.

```
FAILED ...::TestDetect::test_detect_aix[powerpc-64-7.1.0.0-ppc64]
FAILED ...::TestDetect::test_detect_aix[powerpc-32-7.1.0.0-ppc32]
FAILED ...::TestDetect::test_detect_aix[rs6000-None-4.2.1.0-ppc32]
```

## Impact

`conan profile detect` on an AIX machine produces a default profile with `os=Macos` instead of `os=AIX`, along with the settings and binary-compatibility decisions that follow from it. AIX users therefore get an incorrect generated profile and wrong package configuration out of the box, and the AIX portion of the detection test matrix fails.
