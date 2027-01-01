"""python -m pot public-data list, check and compare. They print facts about files, and no value of any series."""

from pathlib import Path

from pot.public.events import FULL, NEW, moons
from pot.public.layout import LayoutError, Section
from pot.public.series import EVENTS, FAMILIES, SERIES
from pot.public.sources import SOURCES, Source
from pot.public.store import StoreError, Wall, compare, download, fetch, load

FOLDER = Path("data/public")


def add_public_data_command(commands) -> None:
    parser = commands.add_parser("public-data", help="the free public files behind the market cases")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list", help="the sources and the names a spec may use; no network")
    for name, words in (
        ("check", "download what is missing, read it, and print facts about the files; never a value"),
        ("compare", "say whether the provider's files differ from the copies here; replaces nothing"),
    ):
        action = actions.add_parser(name, help=words)
        action.add_argument("sources", nargs="*", help="names of sources; all of them if none is given")
        action.add_argument("--folder", type=Path, default=FOLDER, help="where the files are kept")
    parser.set_defaults(handler=run)


def _list() -> int:
    print("SOURCES")
    for source in SOURCES.values():
        print(f"  {source.name}: {source.title}")
        print(f"    terms: {source.terms} ({source.page})")
        print(f"    layout: {source.layout}")
        if source.missing:
            print(f"    missing: {source.missing}")
    print("SERIES")
    for entry in SERIES.values():
        calendars = ", ".join(entry.recipes)
        print(f"  {entry.name}: {entry.about} [{entry.unit}; {calendars}; {'can be held' if entry.holdable else 'cannot be held'}]")
    for prefix, (source, _, about, _) in FAMILIES.items():
        print(f"  {prefix}<column of {source}>: {about} [can be held]")
    print("EVENTS")
    for entry in EVENTS.values():
        print(f"  {entry.name}: {entry.about} ({entry.source or 'computed'})")
    return 0


def _span(table) -> str:
    if table.empty:
        return "no rows"
    return f"{len(table)} rows, {table.index[0]:%Y-%m-%d} to {table.index[-1]:%Y-%m-%d}"


def table_lines(name: str, section: Section) -> list[str]:
    """Rows, dates and column names, and for each column the dates it covers and its holes."""
    table = section.table
    if "known_from" in table.columns:
        return [f"  table {name}: {_span(table)}"]
    lines = [f"  table {name} ({section.name}): {_span(table)}, {len(table.columns)} columns"]
    for column in table.columns:
        there = table[column].dropna()
        if there.empty:
            lines.append(f"    {column}: empty")
            continue
        holes = int(table.loc[there.index[0] : there.index[-1], column].isna().sum())
        lines.append(f"    {column}: {there.index[0]:%Y-%m-%d} to {there.index[-1]:%Y-%m-%d}" + (f", {holes} holes" if holes else ""))
    return lines


def _check(source: Source, folder: Path, get) -> bool:
    print(f"{source.name}: {source.title}")
    if source.parse is None:
        print(f"  not read: {source.missing}")
        return True
    fetched = fetch(source, folder, get)
    print(f"  {fetched} files downloaded, {len(source.files) - fetched} were here")
    copies, sections = load(source, folder)
    for copy in copies:
        print(f"  file {copy.file}: {copy.size} bytes, sha256 {copy.sha256}, downloaded {copy.downloaded}")
    for name, section in sections.items():
        print("\n".join(table_lines(name, section)))
    tables = {source.name: sections}
    found, absent = [], []
    for entry in SERIES.values():
        for frequency, recipe in entry.recipes.items():
            if recipe.sources[0] == source.name:
                try:
                    _first_step(entry, frequency, tables)
                    found.append(f"{entry.name} ({frequency})")
                except LayoutError:
                    absent.append(f"{entry.name} ({frequency})")
    found += [entry.name for entry in EVENTS.values() if entry.source == source.name]
    for prefix, (name, section, _, _) in FAMILIES.items():
        if name == source.name:
            found.append(f"{prefix}* ({len(sections[section].table.columns)} series)")
    print(f"  series found: {', '.join(found) or 'none'}")
    if absent:
        print(f"  series NOT found: {', '.join(absent)}")
    return not absent


def _first_step(entry, frequency, tables) -> None:
    """Whether the column is there. A series that also needs the bill rate is tried without its file."""
    try:
        entry.recipes[frequency].build(tables)
    except KeyError:
        pass  # only the bill rate's file is not at hand here; the column itself was found before


def run(args, get=download) -> int:
    if args.action == "list":
        return _list()
    unknown = sorted(set(args.sources) - set(SOURCES))
    if unknown:
        print(f"no source is called {', '.join(unknown)}")
        return 2
    good = True
    for name in args.sources or SOURCES:
        source = SOURCES[name]
        try:
            if args.action == "check":
                good &= _check(source, args.folder, get)
            elif source.parse is not None:
                for file, answer in compare(source, args.folder, get).items():
                    print(f"{name}/{file}: {answer}")
                    good &= answer != "changed"
        except Wall as error:
            print(f"  STOPPED at a wall: {error}. Nothing is done to get around it.")
            good = False
        except (StoreError, LayoutError) as error:
            print(f"  FAILED: {error}")
            good = False
    if args.action == "check" and not args.sources:
        print(f"moon phases: computed; {len(moons(NEW))} new and {len(moons(FULL))} full moons, 1960 to 2035")
    return 0 if good else 1
