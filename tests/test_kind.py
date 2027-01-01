import pytest

from pot.trial.kind import case_kind
from pot.trial.spec import SpecError


@pytest.mark.parametrize(
    "case, kind", [("cases/toy_momentum", "stock"), ("cases/toy_trend", "market"), ("cases/toy_turn_of_month", "market")]
)
def test_the_kind_of_the_toy_cases(case, kind):
    assert case_kind(case) == kind


@pytest.mark.parametrize(
    "text, message",
    [
        ("title: A case\n", "missing 'kind' in spec"),
        ("", "missing 'kind' in spec"),
        ("kind: bond\n", "kind must be one of"),
        ("kind: [stock]\n", "kind must be one of"),
    ],
)
def test_anything_else_is_refused(tmp_path, text, message):
    (tmp_path / "spec.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(SpecError, match=message):
        case_kind(tmp_path)


def test_only_the_kind_is_read(tmp_path):
    (tmp_path / "spec.yaml").write_text("kind: market\nsample: nonsense\n", encoding="utf-8")
    assert case_kind(tmp_path) == "market"
