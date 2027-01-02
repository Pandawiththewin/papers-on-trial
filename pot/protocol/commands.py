"""The commands freeze-protocol and verify-protocol."""

from pot.protocol.blockers import freeze_blockers
from pot.protocol.freeze_set import ProtocolError
from pot.protocol.frozen import freeze, frozen_path, frozen_version, record_deviations


def _freeze_protocol(args) -> int:
    if args.check:
        blockers = freeze_blockers(args.repository)
        for line in blockers:
            print(line)
        print(f"freeze-protocol: {len(blockers)} things block the freeze" if blockers else "freeze-protocol: nothing blocks the freeze")
        return 1 if blockers else 0
    try:
        frozen = freeze(args.repository, args.version, args.date)
    except ProtocolError as error:
        print(error)
        print("freeze-protocol: refused, nothing was written")
        return 1
    for change in frozen.get("changed", []):
        print(f"{change['file']}: {change['key']} was {change['old']}, is now {change['new']}")
    for change in frozen.get("covered", []):
        print(f"{change['file']}: changed, covered by entry {change['entry']} of DEVIATIONS.md")
    print(f"freeze-protocol: wrote {frozen_path(args.version)}, {len(frozen['files'])} files")
    return 0


def _verify_protocol(args) -> int:
    try:
        if args.record:
            numbers = record_deviations(args.repository)
            print(f"recorded entries: {', '.join(map(str, numbers)) or 'none'}")
        version = frozen_version(args.repository)
    except ProtocolError as error:
        print(error)
        print("verify-protocol: FAIL")
        return 1
    print("verify-protocol: not frozen yet" if version is None else f"verify-protocol: pass, frozen at {version}")
    return 0


def add_commands(commands) -> None:
    """commands: what add_subparsers returned."""
    freezing = commands.add_parser("freeze-protocol", help="list what blocks the freeze of the rules, or write the frozen file")
    what = freezing.add_mutually_exclusive_group(required=True)
    what.add_argument("--check", action="store_true", help="only print what still blocks a freeze")
    what.add_argument("--version", help='v1.0, or v1.1 after the calibration; the rule files themselves say version: "1.0" at both')
    freezing.add_argument("--date", help="the day of the freeze, year-month-day, written into the file")
    freezing.add_argument("--repository", default=".")
    freezing.set_defaults(handler=_freeze_protocol)

    verify = commands.add_parser("verify-protocol", help="check that the frozen rules have not changed")
    verify.add_argument("--record", action="store_true", help="first record the new entries of DEVIATIONS.md")
    verify.add_argument("--repository", default=".")
    verify.set_defaults(handler=_verify_protocol)
