"""T-250: the identity collector's driver CUDA version (E-075, no GPU)."""

from smallbench.step2.series import _banner_cuda_version

# The banner on this machine, as quoted in E-075 (nvidia-smi 620.85.02).
MACHINE_BANNER = """\
+-----------------------------------------------------------------------------------------+
| NVIDIA-SMI 620.85.02              KMD Version: 620.85.02     CUDA UMD Version: 13.5     |
+-----------------------------------------------------------------------------------------+
"""

# The older banner form, which Step 2's parser originally expected.
OLD_BANNER = """\
| NVIDIA-SMI 535.104.05   Driver Version: 535.104.05   CUDA Version: 12.2   |
"""


def test_machine_banner_reads_driver_cuda_version():
    assert _banner_cuda_version(MACHINE_BANNER) == "13.5"


def test_older_banner_still_reads_cuda_version():
    assert _banner_cuda_version(OLD_BANNER) == "12.2"


def test_banner_without_cuda_version_is_none():
    assert _banner_cuda_version("| NVIDIA-SMI 620.85.02   KMD Version: 620.85.02   |") is None
