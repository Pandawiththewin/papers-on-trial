"""Keep Windows from saving a crash report of a process that holds licensed data.

A crash report can include a piece of the process's memory, and Windows writes it
to its own folders, outside the vault. The error mode set here is inherited by
programs this process starts. It covers ordinary crashes. A few kinds, such as a
detected memory corruption, go to Windows Error Reporting whatever a process asks:
docs/owner-setup.md tells the owner how to switch that off.
"""

import sys

SEM_FAILCRITICALERRORS = 0x0001
SEM_NOGPFAULTERRORBOX = 0x0002


def _kernel():
    import ctypes

    return ctypes.windll.kernel32


def no_crash_reports() -> None:
    """Call this before any licensed data is read."""
    if sys.platform != "win32":
        return
    kernel = _kernel()
    kernel.SetErrorMode(kernel.GetErrorMode() | SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX)
