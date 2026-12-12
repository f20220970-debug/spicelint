from pathlib import Path

import pytest

from spicelint.cli import main
from spicelint.model import parse
from spicelint.rules import lint

FIX = Path(__file__).parent / "fixtures"

EXPECTED = {
    "clean.cir": set(),
    "mos_clean.cir": set(),
    "no_ground.cir": {"SL001"},
    "dangling.cir": {"SL002"},
    "floating_cap.cir": {"SL003"},
    "current_cutset.cir": {"SL003"},
    "voltage_loop.cir": {"SL004"},
    "inductor_loop.cir": {"SL004"},
    "duplicate.cir": {"SL005"},
    "subckt.cir": {"SL006", "SL007"},
    "bad_values.cir": {"SL008", "SL002"},
}


@pytest.mark.parametrize("name,codes", sorted(EXPECTED.items()))
def test_fixture_codes(name, codes):
    found = {f.code for f in lint(parse((FIX / name).read_text(), name))}
    assert found == codes


def test_findings_point_at_the_right_line():
    f = lint(parse((FIX / "voltage_loop.cir").read_text()))
    assert [(x.code, x.line) for x in f] == [("SL004", 3)]


def test_continuation_lines_and_comments():
    text = "t\nV1 in 0 5 ; supply\nR1 in\n+ 0 1k\n* R2 in x 1k\n.end"
    assert lint(parse(text)) == []


def test_disable_rule():
    f = lint(parse((FIX / "dangling.cir").read_text()), disabled={"SL002"})
    assert f == []


def test_cli_exit_codes(capsys):
    assert main([str(FIX / "clean.cir")]) == 0
    assert main([str(FIX / "dangling.cir")]) == 0           # warning only
    assert main([str(FIX / "dangling.cir"), "--strict"]) == 1
    assert main([str(FIX / "voltage_loop.cir")]) == 1


def test_cli_json(capsys):
    main([str(FIX / "duplicate.cir"), "--json"])
    out = capsys.readouterr().out
    assert '"code": "SL005"' in out
