import json

import pandas as pd
import pytest

from pot.vault.errors import describe, sanitise, source_map

SECRET = "SECRETVALUE93436"
SOURCE = '''def compute_signal(data):
    return helper(data)


def helper(data):
    raise {error}
'''


def make_repo(tmp_path, error):
    case = tmp_path / "cases" / "demo"
    case.mkdir(parents=True)
    (case / "signal.py").write_text(SOURCE.format(error=error), encoding="utf-8")
    return tmp_path, source_map(tmp_path, ["cases"])


def run(root, setup=""):
    """Run the demo case's code and return the error it raises."""
    path = root / "cases" / "demo" / "signal.py"
    space = {}
    try:
        exec(setup, space)
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), space)
        space["compute_signal"](None)
    except BaseException as error:
        return error
    raise AssertionError("the demo case did not fail")


def test_only_class_file_and_function_come_out(tmp_path):
    root, known = make_repo(tmp_path, f"ValueError('{SECRET}')")
    out = sanitise(describe(run(root)), root, known)
    assert out == {
        "error_class": "ValueError",
        "file": "cases/demo/signal.py",
        "function": "helper",
        "frames_in_repository": "1-5",
        "frames_elsewhere": "1-5",
    }


def test_the_message_is_not_even_in_the_private_note(tmp_path):
    root, _ = make_repo(tmp_path, f"KeyError('{SECRET}')")
    assert SECRET not in json.dumps(describe(run(root)))


@pytest.mark.parametrize(
    "setup,error,expected",
    [
        (f"Odd = type('{SECRET}', (KeyError,), {{}})", "Odd('x')", "KeyError"),
        (f"Odd = type('{SECRET}', (BaseException,), {{}})", "Odd('x')", "unlisted"),
        ("from pandas.errors import MergeError", f"MergeError('{SECRET}')", "MergeError"),
        ("", f"OSError(2, 'gone', '{SECRET}.csv')", "FileNotFoundError"),
    ],
)
def test_class_names_come_from_the_fixed_list(tmp_path, setup, error, expected):
    root, known = make_repo(tmp_path, error)
    out = sanitise(describe(run(root, setup)), root, known)
    assert out["error_class"] == expected
    assert SECRET not in json.dumps(out)


def test_chained_errors_do_not_add_anything(tmp_path):
    root, known = make_repo(tmp_path, f"ValueError('a') from KeyError('{SECRET}')")
    assert SECRET not in json.dumps(sanitise(describe(run(root)), root, known))


def test_a_pandas_error_that_quotes_data(tmp_path):
    root, known = make_repo(tmp_path, "ValueError('unused')")
    try:
        pd.Series([SECRET]).astype(float)
    except ValueError as error:
        assert SECRET in str(error)
        out = sanitise(describe(error), root, known)
    assert SECRET not in json.dumps(out)
    assert (out["file"], out["function"]) == ("unknown", "unknown")


def test_forged_frames_carry_nothing(tmp_path):
    root, known = make_repo(tmp_path, "ValueError('x')")
    real = str(root / "cases" / "demo" / "signal.py")
    (root / "cases" / "demo" / f"{SECRET}.py").write_text("x = 1\n", encoding="utf-8")
    forged = {
        "classes": ["builtins.ValueError"],
        "frames": [
            [real, 93436, "helper"],  # a line the file does not have (the red team's trick)
            [str(root / "cases" / "demo" / f"{SECRET}.py"), 1, "f"],  # a file made during the run
            [real, 6, SECRET],  # a function the file does not have
        ],
        "extra": SECRET,
    }
    out = sanitise(forged, root, known)
    assert out["file"] == "cases/demo/signal.py"
    assert out["function"] == "unknown"
    assert SECRET not in json.dumps(out) and "93436" not in json.dumps(out)


@pytest.mark.parametrize("note", [None, [], "x", {"classes": "x", "frames": 3}, {"classes": [1], "frames": [[1, 2]]}])
def test_nonsense_notes_become_an_unlisted_error(tmp_path, note):
    out = sanitise(note, tmp_path, {})
    assert (out["error_class"], out["file"]) == ("unlisted", "unknown")


def test_deep_recursion_is_banded(tmp_path):
    root, known = make_repo(tmp_path, "ValueError('x')")
    frames = [["elsewhere.py", 1, "f"]] * 777
    assert sanitise({"classes": [], "frames": frames}, root, known)["frames_elsewhere"] == "6+"
