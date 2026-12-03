import math

import pytest

from geovec.cli import EXAMPLES, main
from geovec.engine import Figure, GeoError
from geovec.explain import Report, to_text


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.geo")), ids=lambda p: p.stem)
def test_examples_prove(path):
    report = Report(path.read_text())
    assert all(report.proofs)


def test_treasure_does_not_depend_on_start():
    source = (EXAMPLES / "1-treasure.geo").read_text()
    text = to_text(Report(source))
    assert "does NOT depend on S" in text
    figure = Figure(source)
    here = {"A": (0, 0), "B": (2, 0)}
    for start in [(0, -2), (7, 3)]:
        assert figure.numeric({**here, "S": start})["T"] == pytest.approx((1, 1))


@pytest.mark.parametrize("claim", [
    "collinear(A, B, C)", "perp(A, B, A, C)", "parallel(A, B, A, C)",
    "equal_length(A, B, A, C)", "same(A, B)", "concyclic(A, B, C, D)",
    "concurrent(A, B, C, D, A, C)",
])
def test_false_claims(claim):
    report = Report("point A B C D\nprove " + claim)
    assert report.proofs == [False]
    assert "FALSE" in to_text(report)


def test_true_claims_with_coordinates():
    report = Report("""
point A B C
D = foot(A, B, C)
E = foot(B, C, A)
H = intersect(A, D, B, E)
prove perp(C, H, A, B)
prove concurrent(A, D, B, E, C, H)
G = orthocenter(A, B, C)
prove same(G, H)
O = circumcenter(A, B, C)
prove equal_length(O, A, O, B)
prove collinear(O, H, centroid(A, B, C))
""")
    assert report.proofs == [True] * 5


@pytest.mark.parametrize("claim", [
    "perp(A, right(A), O, A)", "perp(O, A, O, right(A))",
    "parallel(O, right(A), O, left(A))", "perp(O, midpoint(A, B), A, B)",
    "equal_length(O, right(A), O, B)",
])
def test_turns_and_circle_steps_agree_with_the_verdict(claim):
    report = Report("circle A B\nprove " + claim)
    block = report.blocks[-1]
    cancelled = any("cancels, giving 0" in line or "All terms cancel" in line or "times the first" in line for line in block.lines)
    assert cancelled == block.status


def test_steps_show_terms_before_they_cancel():
    text = to_text(Report((EXAMPLES / "2-altitudes.geo").read_text()))
    assert "B·C − r² + r² − B·C. All terms cancel" in text
    treasure = to_text(Report((EXAMPLES / "1-treasure.geo").read_text()))
    assert "½(A + RA − RS) + ½(B + RS − RB)" in treasure or \
        "½(A + RA − RS) + ½(B − RB + RS)" in treasure


def test_intersection_at_a_fixed_fraction_is_explained_with_vectors():
    report = Report("""
point A B C
D = midpoint(B, C)
E = midpoint(C, A)
G = intersect(A, D, B, E)
prove collinear(C, G, midpoint(A, B))
""")
    text = to_text(report)
    assert report.proofs == [True]
    assert "With s = 2/3: ⅓A + ⅓B + ⅓C" in text
    assert "times the first" in text and "coordinates" not in text


def test_intersection_depending_on_the_shape_uses_coordinates():
    report = Report("point A B C D\nX = intersect(A, C, B, D)\nprove collinear(A, X, C)")
    assert report.proofs == [True]
    assert "computed with coordinates" in to_text(report)


def test_circle_points_stay_on_circle():
    points = Figure("circle A").numeric({"A": (10, 10)})
    assert math.hypot(*points["A"]) == pytest.approx(3)


@pytest.mark.parametrize("source, message", [
    ("point A\nB = midpoint(A, C)", "line 2: 'C' is not defined"),
    ("point A B\nC = midpoint(A)", "needs 2"),
    ("point A\nB = __import__('os')", "don't understand"),
    ("point A\nA = right(A)", "already defined"),
    ("point A B\nC = A * B", "line 2"),
    ("point A B C\nD = intersect(A, B, A, B)", "parallel"),
    ("point A\nprove magic(A)", "prove what"),
    ("point A\nB = A / 0", "division by zero"),
])
def test_errors(source, message):
    with pytest.raises(GeoError, match=message):
        Report(source)


def test_cli_exit_codes(tmp_path, capsys):
    good = EXAMPLES / "3-euler-line.geo"
    assert main(["--text", str(good)]) == 0
    assert "3 times the first" in capsys.readouterr().out
    bad = tmp_path / "bad.geo"
    bad.write_text("point A B C\nprove collinear(A, B, C)\n")
    assert main(["--text", str(bad)]) == 1
    bad.write_text("nonsense\n")
    assert main(["--text", str(bad)]) == 2
