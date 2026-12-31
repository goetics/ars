import re
from pathlib import Path

import pytest

from ars.validate import extract_skill_paths

SKILL = Path(__file__).resolve().parents[1] / "skill"
ROUTER = SKILL / "SKILL.md"
GRAPH = SKILL / "blueprints/graphs_and_constraint_dags.md"


@pytest.mark.parametrize(("document", "budget"), [(ROUTER, 80), (GRAPH, 140)])
def test_document_fits_physical_line_budget(document: Path, budget: int) -> None:
    lines = document.read_text(encoding="utf-8").splitlines()
    assert 0 < len(lines) <= budget


def test_section_two_routes_to_graph_blueprint() -> None:
    text = ROUTER.read_text(encoding="utf-8")
    heading = re.search(r"(?m)^(#{1,6})[ \t]+(?:§[ \t]*)?2\b", text)
    assert heading, "Missing section 2"
    boundary = re.compile(rf"(?m)^#{{1,{len(heading[1])}}}[ \t]+")
    following = boundary.search(text, heading.end())
    section = text[heading.start() : following.start() if following else None]
    paths = extract_skill_paths(section)
    assert GRAPH.relative_to(SKILL).as_posix() in paths


def test_graph_blueprint_references_stay_inside_skill() -> None:
    text = GRAPH.read_text(encoding="utf-8")
    for path in extract_skill_paths(text):
        target = (SKILL / path).resolve()
        assert target.is_relative_to(SKILL)
        assert target.is_file()


@pytest.mark.parametrize(
    "pattern",
    [
        r"(?i)\b(?:https?|ftp)://",
        r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b",
        r"(?i)(?:^|[\s(`<])(?:~[/\\]|/(?:home|Users)/|[a-z]:[\\/]Users[\\/])",
        (
            r"(?i)\b(?:localhost|[\w-]+\.(?:internal|local|lan)|10\.\d+\.\d+\.\d+|"
            r"192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+|127\.\d+\.\d+\.\d+)\b"
        ),
    ],
)
def test_graph_blueprint_uses_public_source_ids(pattern: str) -> None:
    assert not re.search(pattern, GRAPH.read_text(encoding="utf-8"))
