"""Runs one paper's signal code in its own process, inside the vault.

Started by pot.vault.run as: python -I -B child.py <source> <case> <panel> <folder>
It may read the exported source, Python itself and <folder>, and write in
<folder>. A hook ends the process at once if the code reaches for anything else:
the network, another program, or any other file. The hook stops careless code.
Python code that sets out to get around it can: it is not a security boundary.
"""

import json
import os
import sys
from pathlib import Path

EXIT_ERROR = 3
EXIT_BLOCKED = 77
FORBIDDEN = (
    "ctypes.", "ftplib.", "http.", "os.exec", "os.fork", "os.posix_spawn", "os.spawn", "os.startfile", "os.system",
    "poplib.", "smtplib.", "socket.", "subprocess.", "telnetlib.", "urllib.", "webbrowser.", "winreg.", "_winapi.",
)  # fmt: skip
PATH_EVENTS = ("os.chmod", "os.link", "os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.symlink", "os.truncate", "shutil.")
WRITING = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def _inside(path, folders) -> bool:
    full = os.path.normcase(os.path.realpath(os.fsdecode(path)))
    return any(full == folder or full.startswith(folder + os.sep) for folder in folders)


def install_hook(readable, writable) -> None:
    """End the process when code reaches outside. Cannot be undone within the process."""
    writable = [os.path.normcase(os.path.realpath(folder)) for folder in writable]
    readable = writable + [os.path.normcase(os.path.realpath(folder)) for folder in readable]

    def hook(event, args):
        if event == "open":
            path, _, flags = args
            if isinstance(path, int) or path is None:
                return
            write = isinstance(flags, int) and flags & WRITING
            allowed = _inside(path, writable if write else readable)
        elif event.startswith(FORBIDDEN):
            allowed = False
        elif event.startswith(PATH_EVENTS):
            allowed = all(_inside(arg, writable) for arg in args if isinstance(arg, (str, bytes, os.PathLike)))
        else:
            return
        if not allowed:
            os._exit(EXIT_BLOCKED)

    sys.addaudithook(hook)


def main(source: str, case: str, panel_file: str, folder: str) -> int:
    sys.path.insert(0, source)
    import ctypes  # noqa: F401  loaded before the hook: libraries probe Windows through it

    from pot.trial.runner import case_signal
    from pot.vault.errors import describe
    from pot.vault.inputs import load_panel, save_signal

    panel = load_panel(panel_file)
    install_hook(readable=[source, sys.prefix, sys.base_prefix], writable=[folder])
    try:
        save_signal(Path(folder) / "signal.npz", case_signal(Path(source) / "cases" / case, panel))
    except BaseException as error:
        (Path(folder) / "error.json").write_text(json.dumps(describe(error)), encoding="utf-8")
        return EXIT_ERROR
    return 0


if __name__ == "__main__":
    # os._exit: nothing the paper's code left behind (exit handlers, threads) gets to run or print.
    code = main(*sys.argv[1:5])
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
