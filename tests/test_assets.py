from __future__ import annotations

import struct
import zlib
from pathlib import Path

import pytest

from ars.assets import (
    check_spec_consistency,
    parse_brand_spec,
    read_ico_dimensions,
    read_png_dimensions,
    verify_assets_bundle,
    verify_blind_directory,
    verify_svg_file,
    wcag_contrast_ratio,
    wcag_relative_luminance,
)
from ars.cli import main as cli_main

SAMPLE_BRAND_MD = """---
schema_version: 1
org: goetics
style_id: engraving
construction_mode: raster_to_vector
color_mode: monochrome
master_viewbox: "0 0 512 512"
surfaces:
  light: ["#FFFFFF", "#FCFBF7"]
  dark: ["#0D1117", "#0A0A0A"]
ink:
  light: "#1A1918"
  dark: "#E8E4DA"
requires_light_dark_variants: true
contact_sheet_check_sizes_px: [64, 32]
favicon_viewbox: "0 0 120 120"
favicon_ico_sizes_px: [16, 32]
og_card_size_px: [1200, 630]
og_card_surface: "#0D1117"
readme_mark_width_px: 240
---

# Brand Spec
"""


def _minimal_png_bytes(width: int, height: int) -> bytes:
    def _chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw_scanline = b"\x00" + (b"\x0d\x11\x17" * width)
    idat = zlib.compress(raw_scanline * height)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _minimal_ico_bytes(sizes: tuple[int, ...]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(sizes))
    entries = bytearray()
    payloads = bytearray()
    offset = 6 + 16 * len(sizes)
    for sz in sizes:
        png = _minimal_png_bytes(sz, sz)
        w_byte = 0 if sz == 256 else sz
        entries.extend(struct.pack("<BBBBHHII", w_byte, w_byte, 0, 0, 1, 32, len(png), offset))
        payloads.extend(png)
        offset += len(png)
    return bytes(header + entries + payloads)


def test_parse_brand_spec_backward_compatibility_and_optional_optical_sizes(tmp_path: Path) -> None:
    brand_path = tmp_path / "BRAND.md"
    brand_path.write_text(SAMPLE_BRAND_MD, encoding="utf-8")
    spec = parse_brand_spec(brand_path)

    assert spec.org == "goetics"
    assert spec.requires_light_dark_variants is True
    assert spec.og_surface_is_dark is True
    assert spec.optical_sizes_px == ()
    assert spec.mark_png_size_px is None
    assert spec.resolved_mark_png_size_px == (512, 512)
    assert spec.lockup_size_px == (512, 620)
    assert wcag_relative_luminance("#0D1117") < 0.05
    assert wcag_contrast_ratio("#E8E4DA", "#0D1117") >= 12.0

    # Optional optical_sizes_px, mark_png_size_px, and lockup_size_px parse cleanly.
    with_opt = SAMPLE_BRAND_MD.replace(
        "readme_mark_width_px: 240",
        "readme_mark_width_px: 240\noptical_sizes_px: [512, 128, 64, 32, 16]\nmark_png_size_px: 1024\nlockup_size_px: [512, 640]",
    )
    brand_path.write_text(with_opt, encoding="utf-8")
    opt_spec = parse_brand_spec(brand_path)
    assert opt_spec.optical_sizes_px == (512, 128, 64, 32, 16)
    assert opt_spec.resolved_mark_png_size_px == (1024, 1024)
    assert opt_spec.lockup_size_px == (512, 640)

    dup_opt = SAMPLE_BRAND_MD.replace(
        "readme_mark_width_px: 240",
        "readme_mark_width_px: 240\noptical_sizes_px: [64, 32, 32]",
    )
    brand_path.write_text(dup_opt, encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        parse_brand_spec(brand_path)


def test_verify_svg_hygiene_catches_forbidden_tags_bg_rects_and_palette_leaks(tmp_path: Path) -> None:
    clean_svg = tmp_path / "clean-mark-dark.svg"
    clean_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" '
        'role="img" aria-label="Legion">'
        '<mask id="m" maskUnits="userSpaceOnUse"><rect width="512" height="512" fill="#fff"/>'
        '<circle cx="256" cy="256" r="40" fill="#000"/></mask>'
        '<path d="M40 40h432v432H40z" fill="#E8E4DA" mask="url(#m)"/>'
        "</svg>\n",
        encoding="utf-8",
    )
    assert (
        verify_svg_file(
            clean_svg,
            expected_viewbox="0 0 512 512",
            allowed_colors=frozenset({"#E8E4DA"}),
            standalone_mark=True,
        )
        == ()
    )

    bad_svg = tmp_path / "bad-mark.svg"
    bad_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="256" height="512">'
        "<style>@font-face { font-family: X; } .s { filter: drop-shadow(0 0 2px #ff0055); }</style>"
        '<rect width="512" height="512" fill="#0D1117"/>'
        '<text x="10" y="20" fill="#ff0055">Live text</text>'
        "</svg>\n",
        encoding="utf-8",
    )
    errs = verify_svg_file(
        bad_svg,
        expected_viewbox="0 0 512 512",
        allowed_colors=frozenset({"#E8E4DA"}),
        standalone_mark=True,
    )
    assert any("@font-face" in e for e in errs)
    assert any("drop-shadow" in e for e in errs)
    assert any("width/height" in e for e in errs)
    assert any("role='img'" in e for e in errs)
    assert any("background <rect>" in e for e in errs)
    assert any("<text>" in e for e in errs)
    assert any("#ff0055" in e for e in errs)


def test_verify_assets_bundle_and_binary_png_ico_decoders(tmp_path: Path) -> None:
    brand_path = tmp_path / "BRAND.md"
    brand_path.write_text(
        SAMPLE_BRAND_MD.replace(
            "readme_mark_width_px: 240",
            "readme_mark_width_px: 240\noptical_sizes_px: [64, 32]",
        ),
        encoding="utf-8",
    )
    brand = parse_brand_spec(brand_path)
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()

    (assets_dir / "legion-mark-dark.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" '
        'role="img" aria-label="legion">'
        '<path d="M10 10h90v90H10z M30 30h50v50H30z" fill="#E8E4DA" fill-rule="evenodd"/></svg>',
        encoding="utf-8",
    )
    (assets_dir / "legion-mark-dark.png").write_bytes(_minimal_png_bytes(512, 512))
    (assets_dir / "legion-mark-light.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" '
        'role="img" aria-label="legion"><path d="M10 10h90v90H10z" fill="#1A1918"/></svg>',
        encoding="utf-8",
    )
    (assets_dir / "legion-mark-light.png").write_bytes(_minimal_png_bytes(512, 512))
    (assets_dir / "legion-lockup-dark.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 620" width="512" height="620" '
        'role="img" aria-label="legion">'
        '<path d="M10 10h90v90H10z M30 30h50v50H30z" fill="#E8E4DA" fill-rule="evenodd"/></svg>',
        encoding="utf-8",
    )
    (assets_dir / "legion-lockup-dark.png").write_bytes(_minimal_png_bytes(512, 620))
    (assets_dir / "legion-lockup-light.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 620" width="512" height="620" '
        'role="img" aria-label="legion"><path d="M10 10h90v90H10z" fill="#1A1918"/></svg>',
        encoding="utf-8",
    )
    (assets_dir / "legion-lockup-light.png").write_bytes(_minimal_png_bytes(512, 620))
    (assets_dir / "legion-mark-32-dark.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="32" height="32" '
        'role="img" aria-label="legion"><path d="M4 4h24v24H4z" fill="#E8E4DA"/></svg>',
        encoding="utf-8",
    )
    (assets_dir / "favicon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">'
        "<style>path{fill:#1A1918}@media(prefers-color-scheme:dark){path{fill:#E8E4DA}}</style>"
        '<path d="M10 10h100v100H10z"/></svg>',
        encoding="utf-8",
    )
    (assets_dir / "favicon.ico").write_bytes(_minimal_ico_bytes((16, 32)))
    (assets_dir / "og-card.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630">'
        '<rect width="1200" height="630" fill="#0D1117"/>'
        '<path d="M40 40h200v200H40z" fill="#E8E4DA"/></svg>',
        encoding="utf-8",
    )
    (assets_dir / "og-card.png").write_bytes(_minimal_png_bytes(1200, 630))

    assert read_png_dimensions(assets_dir / "og-card.png") == (1200, 630)
    assert read_ico_dimensions(assets_dir / "favicon.ico") == ((16, 16), (32, 32))
    assert verify_assets_bundle(brand, assets_dir, slug="legion") == ()

    # Corrupt OG PNG dimensions and verify CLI catches it with exit status 1.
    (assets_dir / "og-card.png").write_bytes(_minimal_png_bytes(800, 400))
    with pytest.raises(SystemExit) as exc_info:
        cli_main(
            [
                "verify-assets",
                "--brand",
                str(brand_path),
                "--assets-dir",
                str(assets_dir),
                "--slug",
                "legion",
            ]
        )
    assert exc_info.value.code == 1


def test_spec_consistency_and_blind_directory_leak_guards(tmp_path: Path) -> None:
    spec_path = tmp_path / "refinement-spec.md"
    spec_path.write_text(
        "# Refinement Spec\n\n"
        "| Candidate | Title |\n"
        "| :--- | :--- |\n"
        "| **`F1`** | Dignified |\n"
        "| **`F2`** | Nightmare |\n\n"
        "### `F1` — Dignified\n"
        "- **Generation Brief (`F1`):** prompt one\n"
        "- **Observed Rendered Output (`F1`):** rendered one\n\n"
        "### `F2` — Nightmare\n"
        "- **Generation Brief (`F2`):** prompt two\n"
        "- **Observed Rendered Output (`F2`):** rendered two\n",
        encoding="utf-8",
    )
    ok_rep = check_spec_consistency(spec_path, require_observed=True)
    assert ok_rep.ok
    assert ok_rep.table_ids == ("F1", "F2")
    assert ok_rep.observed_ids == ("F1", "F2")

    # Drop Observed Output for F2 and introduce orphan prompt F3 -> deterministic failure.
    spec_path.write_text(
        "# Drifted Spec\n\n"
        "| Candidate | Title |\n"
        "| :--- | :--- |\n"
        "| **`F1`** | Dignified |\n"
        "| **`F2`** | Nightmare |\n\n"
        "### `F1` — Dignified\n"
        "- **Generation Brief (`F1`):** prompt one\n"
        "- **Observed Rendered Output (`F1`):** rendered one\n\n"
        "### `F2` — Nightmare\n"
        "- **Generation Brief (`F3`):** wrong id\n",
        encoding="utf-8",
    )
    bad_rep = check_spec_consistency(spec_path, require_observed=True)
    assert not bad_rep.ok
    assert len(bad_rep.errors) >= 2

    # Blind Stage-1 directory must contain only neutral image files and zero project/concept leaks.
    clean_blind = tmp_path / "eval_set_01"
    clean_blind.mkdir()
    (clean_blind / "candidate_alpha.png").write_bytes(_minimal_png_bytes(64, 64))
    assert verify_blind_directory(clean_blind, forbidden_terms=("legion", "magistrate", "chancery")) == ()

    leaky_blind = tmp_path / "legion_blind"
    leaky_blind.mkdir()
    (leaky_blind / "magistrate_01.png").write_bytes(_minimal_png_bytes(64, 64))
    (leaky_blind / "notes.json").write_text("{}", encoding="utf-8")
    leak_errs = verify_blind_directory(leaky_blind, forbidden_terms=("legion", "magistrate"))
    assert any("directory name" in e and "legion" in e for e in leak_errs)
    assert any("filename" in e and "magistrate" in e for e in leak_errs)
    assert any("non-image file" in e for e in leak_errs)
