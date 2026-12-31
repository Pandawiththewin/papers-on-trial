"""The release program: one real-data run, from the licensed file to a signed report.

The launcher starts it inside the vault, from the exported commit, after checking
its hashes. Nothing here prints: the exit code is all the launcher learns.

  prepare    put the run on record, read the ledger, refuse early if nothing may leave, lint the case
  load       read the licensed file; in check mode cut it at the paper's last sample year
  signal     run the paper's code in its own process
  lookahead  run it again on data cut at random months; the past must not change
  portfolio  form portfolios with the shared engine (no per-paper code from here on)
  gate       apply the release rules, compare with earlier releases, write the ledger
             (from "signal" on, a failure leaves as the stage and one fixed word)
  then sign, scan, copy to the outbox, and scan the outbox and the repository
"""

import os
import secrets
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

EXIT_RELEASED = 0
EXIT_REFUSED = 10
EXIT_ERROR_REPORT = 11
EXIT_SCAN_FINDING = 12
EXIT_NOTHING_LEFT = 13


@dataclass(frozen=True)
class RunConfig:
    vault: Path
    source: Path  # the exported commit, inside the vault
    outbox: Path
    repository: Path  # scanned, never written
    paper_id: str
    mode: str
    run_id: str
    commit: str
    wall_sha256: str

    @property
    def work(self) -> Path:
        return self.vault / "work" / self.run_id


class Refused(Exception):
    """The run ends with a refusal report. The reason is one of pot.vault.report.REFUSALS."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class ChildFailed(Exception):
    """The paper's process did not finish. How is for the owner's log only; its own note is error.json."""


def _child_environment(folder: Path) -> dict:
    """Built from nothing, so no account detail or setting of the launcher's session reaches the child."""
    home = folder / "home"
    home.mkdir()
    keep = {name: os.environ[name] for name in ("SYSTEMROOT", "LD_LIBRARY_PATH") if name in os.environ}
    homes = ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA")
    return {**keep, "PATH": "", **{name: str(home) for name in homes}}


def _run_signal(config: RunConfig, name: str, panel, minutes: int):
    """Run the paper's code on a panel in a fresh folder and read back its signal."""
    from pot.vault.child import EXIT_BLOCKED, EXIT_ERROR
    from pot.vault.inputs import load_signal, save_panel

    folder = config.work / name
    folder.mkdir(parents=True)
    panel_file = config.work / f"{name}_panel.npz"
    save_panel(panel_file, panel)
    child = config.source / "pot" / "vault" / "child.py"
    command = [sys.executable, "-I", "-B", str(child), str(config.source), config.paper_id, str(panel_file), str(folder)]
    # Its own invisible console: the child's audit hook does not see a write to the console itself.
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    with open(config.work / f"{name}.log", "wb") as log:
        try:
            done = subprocess.run(
                command, stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=folder,
                env=_child_environment(folder), creationflags=flags, timeout=60 * minutes,
            )  # fmt: skip
        except subprocess.TimeoutExpired:
            raise ChildFailed("timeout") from None
        finally:
            panel_file.unlink()
    if done.returncode == EXIT_ERROR:
        raise ChildFailed("error")
    if done.returncode != 0:
        raise ChildFailed("blocked" if done.returncode == EXIT_BLOCKED else "died")
    return load_signal(folder / "signal.npz", panel)


def _check_lookahead(config: RunConfig, panel, signal, rules) -> None:
    """Recompute the signal on data cut at random months. Months up to the cut must not change."""
    from pot.battery.truncation import count_changed

    filled = signal.dropna(how="all").index
    candidates = [int(month) for month in filled if month < panel["yyyymm"].max()]
    if not candidates:
        raise Refused("no_releasable_months")
    # Drawn after the full signal exists, so the paper's code cannot know which months are tested.
    cuts = secrets.SystemRandom().sample(candidates, min(rules.lookahead_cuts, len(candidates)))
    for number, cut in enumerate(sorted(cuts), start=1):
        part = _run_signal(config, f"cut{number}", panel[panel["yyyymm"] <= cut], rules.child_timeout_minutes)
        if count_changed(signal, part, cut):
            raise Refused("lookahead_failed")


def _check_separate(config: RunConfig, panel, signal, rules) -> None:
    """Recompute the signal on random halves of the stocks, their histories under exchanged stock numbers.

    Every value must follow its history exactly. A run that fails in any way gives the same refusal,
    so the paper's code cannot say more by choosing how it fails.
    """
    from pot.battery.separate import count_moved, half_panels

    # Drawn after the full signal exists, so the paper's code cannot know the halves.
    halves = half_panels(panel, rules.separation_halves, secrets.SystemRandom())
    for number, half in enumerate(halves, start=1):
        name = f"half{number}"
        try:
            part = _run_signal(config, name, half.panel, rules.child_timeout_minutes)
            moved = count_moved(signal, part, half.names)
        except Exception as error:
            note = f"{name}: {type(error).__name__} {error if isinstance(error, ChildFailed) else ''}"
        else:
            if not moved:
                continue
            note = f"{name}: {moved} values did not follow their stock"
        (config.work / "separation.log").write_text(note + "\n", encoding="ascii", errors="replace")
        raise Refused("not_stock_by_stock")


def _produce(config: RunConfig, progress: dict) -> bytes:
    """Everything up to the report's bytes. progress["stage"] says where an error happened."""
    from pot.battery.lint import lint_case
    from pot.stats.params import load_params
    from pot.trial.runner import case_portfolio
    from pot.trial.spec import load_spec
    from pot.vault.differencing import Release, exposes_a_stock
    from pot.vault.inputs import load_crsp_monthly
    from pot.vault.ledger import Ledger
    from pot.vault.release import InteriorGap, RunIdentity, build_release, month_log
    from pot.vault.report import SEALED
    from pot.vault.rules import load_rules

    rules = load_rules(config.source / "protocol" / "release_rules.yaml")
    params = load_params(config.source / "protocol" / "verdict_rules.yaml")
    ledger = Ledger(config.vault / "gate" / "ledger")
    earlier_runs = len(ledger.runs(config.paper_id))
    ledger.start(config.paper_id, config.run_id)
    sealed = ledger.sealed(config.paper_id)
    if sealed is not None:
        if config.mode == SEALED:
            return sealed.report  # the same bytes again, for when the outbox copy was lost
        raise Refused("already_sealed")
    if earlier_runs >= rules.max_runs_per_paper:
        raise Refused("too_many_runs")
    case = config.source / "cases" / config.paper_id
    if not lint_case(case).passed:
        raise Refused("case_code_rejected")
    spec = load_spec(case / "spec.yaml")
    checks = ledger.checks(config.paper_id)
    if config.mode != SEALED and len(checks) >= rules.max_check_releases:
        raise Refused("too_many_checks")

    progress["stage"] = "load"
    panel = load_crsp_monthly(config.vault)
    last = params.data_end if config.mode == SEALED else spec.sample_end_year * 100 + 12
    panel = panel[panel["yyyymm"] <= last].reset_index(drop=True)

    progress["stage"] = "signal"
    signal = _run_signal(config, "signal", panel, rules.child_timeout_minutes)
    progress["stage"] = "lookahead"
    _check_lookahead(config, panel, signal, rules)
    _check_separate(config, panel, signal, rules)

    progress["stage"] = "portfolio"
    monthly, holdings = case_portfolio(spec, panel, signal)
    if monthly.empty:
        raise Refused("no_releasable_months")

    progress["stage"] = "gate"
    identity = RunIdentity(config.paper_id, config.run_id, config.commit, config.wall_sha256, config.mode)
    last_month = int(panel["yyyymm"].max())
    log = month_log(spec, holdings, config.mode, rules, params, last_month)
    (config.work / "months.log").write_text(log, encoding="ascii")
    try:
        result = build_release(spec, monthly, holdings, identity, rules, params, last_month)
    except InteriorGap:
        raise Refused("interior_gap") from None
    if not result.own_months:  # not one of the paper's own months
        raise Refused("no_releasable_months")
    release = Release(result.cells, result.precision, monthly=config.mode == SEALED)
    # Of every paper, not only this one: a reader can subtract any two reports.
    if exposes_a_stock(release, [entry.release for entry in ledger.all_entries()], rules):
        raise Refused("differencing")
    return ledger.add(result.report, release)


def _other_report(config: RunConfig, status: str, body: dict) -> bytes:
    from pot.vault.release import RunIdentity, base_report
    from pot.vault.report import to_bytes
    from pot.vault.rules import load_rules

    identity = RunIdentity(config.paper_id, config.run_id, config.commit, config.wall_sha256, config.mode)
    rules = load_rules(config.source / "protocol" / "release_rules.yaml")
    return to_bytes({**base_report(identity, rules, status), **body})


def _marks(config: RunConfig):
    from pot.synth.canary import TAG_FILE, marks_from_text

    path = config.vault / "gate" / TAG_FILE
    return marks_from_text(path.read_text(encoding="ascii")) if path.exists() else None


def _is_signed_report(path: Path, signers: Path) -> bool:
    from pot.vault.report import ReportError, from_bytes
    from pot.vault.sign import signature_path, verify_bytes

    try:
        data = path.read_bytes()
        report = from_bytes(data)
    except (OSError, ReportError):
        return False
    if path.name != f"{report['run_id']}.json":  # a file name can carry data too
        return False
    return signature_path(path).is_file() and verify_bytes(data, signature_path(path), signers)


def sweep_outbox(outbox: Path, quarantine: Path, signers: Path) -> int:
    """Move everything that is not a signed, valid report back into the vault. Returns how many."""
    keep = set()
    for path in outbox.glob("*.json"):
        if _is_signed_report(path, signers):
            keep |= {path.name, path.name + ".sig"}
    strangers = [path for path in outbox.iterdir() if path.name not in keep]
    if strangers:
        quarantine.mkdir(parents=True, exist_ok=True)
    for path in strangers:
        shutil.move(str(path), str(quarantine / path.name))
    return len(strangers)


def _send(config: RunConfig, data: bytes) -> bool:
    """Sign, scan and copy to the outbox. Returns whether every scan was clean."""
    from pot.vault.dates import hide_time
    from pot.vault.report import from_bytes
    from pot.vault.scan import scan_file, scan_tree
    from pot.vault.sign import sign_file

    marks = _marks(config)
    run_id = from_bytes(data)["run_id"]  # an older one when a sealed report is sent again
    staged = config.work / "staged" / f"{run_id}.json"
    staged.parent.mkdir()
    staged.write_bytes(data)
    signature = sign_file(staged, config.vault / "gate" / "signing_key")
    if scan_file(staged, staged.name, marks):
        return False
    config.outbox.mkdir(parents=True, exist_ok=True)
    strangers = sweep_outbox(config.outbox, config.work / "quarantine", config.vault / "gate" / "release_signers")
    sent = [config.outbox / path.name for path in (staged, signature)]
    try:
        for path, target in zip((staged, signature), sent):
            shutil.copyfile(path, target)
        return strangers == 0 and not scan_tree(config.outbox, marks) and not scan_tree(config.repository, marks)
    finally:  # last, because the scan reads the files
        for target in sent:
            if target.exists():
                hide_time(target, run_id)
        hide_time(config.outbox, config.run_id)


def run_vault(config: RunConfig) -> int:
    """One run. Returns an exit code; never raises and never prints."""
    try:
        from pot.vault import crash

        crash.no_crash_reports()
        from pot.vault.errors import AFTER_PAPER_CODE, describe, sanitise, source_map
        from pot.vault.report import EARLY_STAGES, ERROR, REFUSED

        config.work.mkdir(parents=True, exist_ok=True)
        known = source_map(config.source, ["pot"])
        progress = {"stage": "prepare"}
        try:
            data, code = _produce(config, progress), EXIT_RELEASED
        except Refused as refusal:
            data, code = _other_report(config, REFUSED, {"refusal": refusal.reason}), EXIT_REFUSED
        except Exception as error:
            stage = progress["stage"]
            if stage in EARLY_STAGES:
                body = {"stage": stage, "child_exit": "not_run", **sanitise(describe(error), config.source, known)}
            else:  # the paper's code may have chosen this error
                body = {"stage": stage, "error_class": AFTER_PAPER_CODE}
            data, code = _other_report(config, ERROR, {"error": body}), EXIT_ERROR_REPORT
            _keep_traceback(config, error)
        return code if _send(config, data) else EXIT_SCAN_FINDING
    except Exception as error:
        _keep_traceback(config, error)
        return EXIT_NOTHING_LEFT


def _keep_traceback(config: RunConfig, error: BaseException) -> None:
    """The full error, for the owner's eyes only, in the vault."""
    import traceback

    try:
        with open(config.work / "error.log", "a", encoding="utf-8") as log:
            traceback.print_exception(error, file=log)
    except OSError:
        pass


def _only_the_engine_is_importable(source: Path) -> bool:
    """Nothing next to pot/ may be importable: a stray numpy.py there would run instead of the real one."""
    for entry in source.iterdir():
        if entry.suffix.lower() in (".py", ".pyc", ".pyd", ".so"):
            return False
        if entry.is_dir() and entry.name != "pot" and any(entry.glob("__init__.*")):
            return False
    return True


def main(arguments) -> int:
    """run.py VAULT SOURCE OUTBOX REPOSITORY PAPER MODE RUN_ID COMMIT WALL_SHA256"""
    vault, source, outbox, repository = (Path(argument).resolve() for argument in arguments[:4])
    config = RunConfig(vault, source, outbox, repository, *arguments[4:9])
    config.work.mkdir(parents=True, exist_ok=True)
    # From here on this process has no console to print to, whatever goes wrong.
    log = os.open(config.work / "run.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    os.dup2(log, 1)
    os.dup2(log, 2)
    if not _only_the_engine_is_importable(source):
        return EXIT_NOTHING_LEFT
    sys.path.insert(0, str(source))
    import pot

    if Path(pot.__file__).resolve().parent != source / "pot":
        return EXIT_NOTHING_LEFT  # another copy of the engine would run instead of the checked one
    return run_vault(config)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
