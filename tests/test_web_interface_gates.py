import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skill"


def test_web_interface_gate_route() -> None:
    router = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    path = "blueprints/web_interface_gates.md"
    rows = [line for line in router.splitlines() if f"]({path})" in line]
    assert len(rows) == 1
    assert rows[0].startswith("| ")
    assert rows[0].endswith(" |")
    assert f"[{path}]({path})" in rows[0]
    gate = (SKILL / path).read_text(encoding="utf-8")
    checks, peer = gate.split("## Host-to-Visualization Peer Contract")
    for term in ("G1", "Playwright", "axe-core", "tokens.css", "DESIGN-TOKENS.md"):
        assert term in checks
    assert re.findall(r"^(\d+)\. ", peer, re.MULTILINE) == ["1", "2", "3", "4"]
    for term in ("forced-colors", "ResizeObserver", "filterScope", "tabindex"):
        assert term in peer
