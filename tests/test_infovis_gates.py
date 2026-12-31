from __future__ import annotations

import re
import shutil
from pathlib import Path

from ars.validate import validate_skill_tree

SKILL = Path(__file__).resolve().parents[1] / "skill"


def _parse_frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    assert lines, "Empty skill file"
    assert lines[0] == "---", "Missing YAML frontmatter opening fence"
    end = lines.index("---", 1)
    fm: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip("'\"")
    return fm


def test_infovis_gates_route_and_peer_contract() -> None:
    router = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    path = "blueprints/infovis_gates.md"
    rows = [line for line in router.splitlines() if f"]({path})" in line]
    assert len(rows) == 1
    assert rows[0].startswith("| ")
    assert rows[0].endswith(" |")
    assert f"[{path}]({path})" in rows[0]

    gate = (SKILL / path).read_text(encoding="utf-8")
    assert "(host_to_visualization_contract.md)" in gate
    assert "(../skills/infovis-peer/SKILL.md)" in gate

    contract = (SKILL / "blueprints/host_to_visualization_contract.md").read_text(encoding="utf-8")
    assert re.findall(r"^(\d+)\. ", contract, re.MULTILINE) == ["1", "2", "3", "4"]
    for tok in (
        "--surface-canvas",
        "--fg-primary",
        "--fg-muted",
        "--border-subtle",
        "--font-sans",
        "--font-mono",
        "--viz-cat-1..4",
        "--status-error",
        "--status-warn",
        "1440",
        "768",
        "375px",
        "//",
        'tabindex="0"',
        'role="button"',
        ":focus-visible",
        "Enter",
        "Space",
        "Reset filter",
        "<title>",
        "<desc>",
        "axe-core",
        "<table>",
    ):
        assert tok in contract


def test_infovis_peer_skill_alignment_and_genericization() -> None:
    skill_dir = SKILL / "skills" / "infovis-peer"
    skill_md = skill_dir / "SKILL.md"
    license_md = skill_dir / "LICENSE"
    assert skill_md.is_file()
    assert license_md.is_file()
    assert "MIT License" in license_md.read_text(encoding="utf-8")

    text = skill_md.read_text(encoding="utf-8")
    fm = _parse_frontmatter(text)
    assert fm["name"] == skill_dir.name == "infovis-peer"
    assert fm["license"] == "MIT"

    expected_refs = {
        "references/static-reports.md": ("NEVER", "tabular-nums", "<figcaption>", "<table>"),
        "references/presentations.md": ("1280\u00d7720", "zero-based", "<svg>", "<table>"),
        "references/technical-diagrams.md": ("stroke-dasharray", "observed", "mermaid-source", "<table>"),
        "references/web-interactive-contract.md": ("--viz-cat-1..4", "1440px", "Reset filter", "axe-core"),
    }
    for rel, required_terms in expected_refs.items():
        assert f"({rel})" in text
        ref_path = skill_dir / rel
        assert ref_path.is_file()
        ref_text = ref_path.read_text(encoding="utf-8")
        for term in required_terms:
            assert term in ref_text, f"Missing substantive requirement {term!r} in {rel}"

    # Verify zero benchmark-specific leaks from M1-M4 or H1-H4.
    leak_re = re.compile(
        r"\b(?:M[1-4]|H[1-4]|SRC-2026|ARCH-2026|Baseline-A|Indexed-C|Full-D|"
        r"SYS-0[1-8]|ENG-0[1-8]|Pipe-Hybrid|Ref-Core|Dense-Turbo|"
        r"data-system-id|data-engine-id|144 hrs|n=48|n=32|n=60|n=40|"
        r"14/18|18/18|data_flow|gate_rejection|provenance_audit)\b"
    )
    for md in sorted(skill_dir.rglob("*.md")):
        content = md.read_text(encoding="utf-8")
        assert not leak_re.search(content), f"Benchmark-specific leak in {md.name}"


def test_transitive_routing_preserves_top_level_and_nested_orphan_guards(tmp_path: Path) -> None:
    isolated = tmp_path / "skill"
    shutil.copytree(SKILL, isolated)

    # 1. Deleting a top-level patterns/ row from SKILL.md must still fail even if skills/research links it.
    router = isolated / "SKILL.md"
    original = router.read_text(encoding="utf-8")
    without_eval = "\n".join(
        line for line in original.splitlines() if "patterns/rating_and_eval_design.md" not in line
    )
    router.write_text(without_eval + "\n", encoding="utf-8")
    _, errs_top = validate_skill_tree(isolated)
    assert any("orphan specification 'patterns/rating_and_eval_design.md'" in e for e in errs_top)

    # 2. Adding an unlinked reference under skills/infovis-peer/references/ must fail orphan detection.
    router.write_text(original, encoding="utf-8")
    (isolated / "skills" / "infovis-peer" / "references" / "orphan.md").write_text(
        "# Orphan\n", encoding="utf-8"
    )
    _, errs_nested = validate_skill_tree(isolated)
    assert any("orphan specification 'skills/infovis-peer/references/orphan.md'" in e for e in errs_nested)
