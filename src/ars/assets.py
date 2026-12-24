from __future__ import annotations

import re
import struct
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

HEX_COLOR_RE = re.compile(r"^#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})$")
INLINE_HEX_RE = re.compile(r"#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b")
VIEWBOX_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s*$")
FORBIDDEN_SVG_TAGS: frozenset[str] = frozenset(
    {"image", "script", "text", "tspan", "filter", "foreignObject"}
)
MASK_ONLY_COLORS: frozenset[str] = frozenset({"#ffffff", "#000000"})

TABLE_ROW_ID_RE = re.compile(r"^\|\s*\*{0,2}`?([A-Za-z]\d*|[0-9]{2})`?\*{0,2}\s*\|")
HEADING_CANDIDATE_RE = re.compile(
    r"^#{2,4}\s+(?:Concept\s+|Candidate\s+)?\*{0,2}`?([A-Za-z]\d*|[0-9]{2})`?\*{0,2}(?:\s+|[—:-])"
)
PROMPT_MARKER_RE = re.compile(
    r"(?:Generation\s+Brief|Prompt)\s*(?:\(`?([A-Za-z]\d*|[0-9]{2})`?\))?\s*:",
    re.IGNORECASE,
)
OBSERVED_MARKER_RE = re.compile(
    r"(?:Observed(?:\s+Rendered)?\s+Output|Rendered\s+Observation)\s*(?:\(`?([A-Za-z]\d*|[0-9]{2})`?\))?\s*:",
    re.IGNORECASE,
)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def normalize_hex(raw: str) -> str:
    value = raw.strip()
    if not HEX_COLOR_RE.fullmatch(value):
        raise ValueError(f"invalid hex color {raw!r}")
    lowered = value.lower()
    if len(lowered) == 4:
        return f"#{lowered[1] * 2}{lowered[2] * 2}{lowered[3] * 2}"
    return lowered


def parse_viewbox(raw: str) -> tuple[float, float, float, float]:
    match = VIEWBOX_RE.fullmatch(raw)
    if match is None:
        raise ValueError(f"invalid SVG viewBox {raw!r}")
    min_x, min_y, width, height = (float(match.group(i)) for i in range(1, 5))
    if width <= 0 or height <= 0:
        raise ValueError(f"viewBox width and height must be positive in {raw!r}")
    return min_x, min_y, width, height


def wcag_relative_luminance(hex_color: str) -> float:
    norm = normalize_hex(hex_color)
    channels = (int(norm[1:3], 16) / 255.0, int(norm[3:5], 16) / 255.0, int(norm[5:7], 16) / 255.0)
    linear = tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def wcag_contrast_ratio(hex_a: str, hex_b: str) -> float:
    lum_a = wcag_relative_luminance(hex_a)
    lum_b = wcag_relative_luminance(hex_b)
    lighter, darker = (lum_a, lum_b) if lum_a >= lum_b else (lum_b, lum_a)
    return (lighter + 0.05) / (darker + 0.05)


@dataclass(frozen=True)
class BrandSpec:
    schema_version: int
    org: str
    style_id: str
    construction_mode: str
    color_mode: str
    master_viewbox: str
    surfaces_light: tuple[str, ...]
    surfaces_dark: tuple[str, ...]
    ink_light: str
    ink_dark: str
    requires_light_dark_variants: bool
    contact_sheet_check_sizes_px: tuple[int, ...]
    favicon_viewbox: str
    favicon_ico_sizes_px: tuple[int, ...]
    og_card_size_px: tuple[int, int]
    og_card_surface: str
    readme_mark_width_px: int
    optical_sizes_px: tuple[int, ...] = ()
    mark_png_size_px: int | None = None
    lockup_size_px: tuple[int, int] = (1200, 320)

    @property
    def og_surface_is_dark(self) -> bool:
        return wcag_relative_luminance(self.og_card_surface) < 0.5

    @property
    def resolved_mark_png_size_px(self) -> tuple[int, int]:
        if self.mark_png_size_px is not None:
            return (self.mark_png_size_px, self.mark_png_size_px)
        _, _, vb_w, vb_h = parse_viewbox(self.master_viewbox)
        return (int(vb_w), int(vb_h))


def _strip_quotes(raw: str) -> str:
    val = raw.strip()
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def _parse_inline_list(raw: str) -> list[str]:
    val = raw.strip()
    if not (val.startswith("[") and val.endswith("]")):
        raise ValueError(f"expected inline YAML list '[...]', got {raw!r}")
    inner = val[1:-1].strip()
    if not inner:
        return []
    return [_strip_quotes(part) for part in inner.split(",")]


def _parse_positive_int_list(raw_items: list[str], field_name: str) -> tuple[int, ...]:
    if not raw_items:
        raise ValueError(f"{field_name} must be a non-empty list of positive integers")
    parsed: list[int] = []
    for item in raw_items:
        if not re.fullmatch(r"\d+", item):
            raise ValueError(f"{field_name} contains non-integer {item!r}")
        num = int(item)
        if num <= 0:
            raise ValueError(f"{field_name} values must be > 0, got {num}")
        parsed.append(num)
    return tuple(parsed)


def parse_brand_spec(brand_md_path: Path) -> BrandSpec:
    text = brand_md_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("BRAND.md is missing leading YAML frontmatter fence '---'")
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("BRAND.md YAML frontmatter fence '---' is unclosed")

    flat: dict[str, str] = {}
    nested: dict[str, dict[str, str]] = {}
    current_section: str | None = None

    for raw_line in lines[1:end_idx]:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if ":" not in stripped:
            raise ValueError(f"malformed frontmatter line {raw_line!r}")
        key, _, rest = stripped.partition(":")
        key = key.strip()
        val = rest.strip()
        if indent == 0:
            if not val:
                current_section = key
                nested.setdefault(key, {})
            else:
                current_section = None
                flat[key] = val
        else:
            if current_section is None:
                raise ValueError(f"unexpected indented frontmatter line {raw_line!r}")
            nested[current_section][key] = val

    if flat.get("schema_version") != "1":
        raise ValueError(f"expected schema_version: 1, got {flat.get('schema_version')!r}")

    org = _strip_quotes(flat.get("org", ""))
    style_id = _strip_quotes(flat.get("style_id", ""))
    if not org or not style_id:
        raise ValueError("org and style_id must be non-empty strings")

    construction_mode = _strip_quotes(flat.get("construction_mode", ""))
    if construction_mode not in {"raster_to_vector", "pure_svg"}:
        raise ValueError(f"invalid construction_mode {construction_mode!r}")

    color_mode = _strip_quotes(flat.get("color_mode", ""))
    if color_mode not in {"monochrome", "ink_plus_accent"}:
        raise ValueError(f"invalid color_mode {color_mode!r}")

    req_variants_raw = flat.get("requires_light_dark_variants", "")
    if req_variants_raw not in {"true", "false"}:
        raise ValueError("requires_light_dark_variants must be boolean true or false")
    requires_light_dark_variants = req_variants_raw == "true"

    master_viewbox = _strip_quotes(flat.get("master_viewbox", ""))
    favicon_viewbox = _strip_quotes(flat.get("favicon_viewbox", ""))
    parse_viewbox(master_viewbox)
    parse_viewbox(favicon_viewbox)

    surfaces = nested.get("surfaces", {})
    if "light" not in surfaces or "dark" not in surfaces:
        raise ValueError("surfaces.light and surfaces.dark are required")
    surfaces_light = tuple(normalize_hex(c) for c in _parse_inline_list(surfaces["light"]))
    surfaces_dark = tuple(normalize_hex(c) for c in _parse_inline_list(surfaces["dark"]))
    if not surfaces_light or not surfaces_dark:
        raise ValueError("surfaces.light and surfaces.dark must be non-empty hex lists")

    ink = nested.get("ink", {})
    if "light" not in ink or "dark" not in ink:
        raise ValueError("ink.light and ink.dark are required")
    ink_light = normalize_hex(_strip_quotes(ink["light"]))
    ink_dark = normalize_hex(_strip_quotes(ink["dark"]))
    og_card_surface = normalize_hex(_strip_quotes(flat.get("og_card_surface", "")))

    check_sizes = _parse_positive_int_list(
        _parse_inline_list(flat.get("contact_sheet_check_sizes_px", "")),
        "contact_sheet_check_sizes_px",
    )
    ico_sizes = _parse_positive_int_list(
        _parse_inline_list(flat.get("favicon_ico_sizes_px", "")),
        "favicon_ico_sizes_px",
    )
    og_dims = _parse_positive_int_list(
        _parse_inline_list(flat.get("og_card_size_px", "")),
        "og_card_size_px",
    )
    if len(og_dims) != 2:
        raise ValueError("og_card_size_px must contain exactly [W, H]")

    readme_w_raw = _strip_quotes(flat.get("readme_mark_width_px", ""))
    if not re.fullmatch(r"\d+", readme_w_raw) or int(readme_w_raw) <= 0:
        raise ValueError("readme_mark_width_px must be a positive integer")

    optical_sizes: tuple[int, ...] = ()
    if "optical_sizes_px" in flat:
        optical_sizes = _parse_positive_int_list(
            _parse_inline_list(flat["optical_sizes_px"]),
            "optical_sizes_px",
        )
        if len(set(optical_sizes)) != len(optical_sizes):
            raise ValueError("optical_sizes_px must not contain duplicate pixel sizes")

    mark_png_size_px: int | None = None
    if "mark_png_size_px" in flat:
        mp_raw = _strip_quotes(flat["mark_png_size_px"])
        if not re.fullmatch(r"\d+", mp_raw) or int(mp_raw) <= 0:
            raise ValueError("mark_png_size_px must be a positive integer")
        mark_png_size_px = int(mp_raw)

    lockup_size_px: tuple[int, int] = (1200, 320)
    if "lockup_size_px" in flat:
        lu_dims = _parse_positive_int_list(
            _parse_inline_list(flat["lockup_size_px"]),
            "lockup_size_px",
        )
        if len(lu_dims) != 2:
            raise ValueError("lockup_size_px must contain exactly [W, H]")
        lockup_size_px = (lu_dims[0], lu_dims[1])

    return BrandSpec(
        schema_version=1,
        org=org,
        style_id=style_id,
        construction_mode=construction_mode,
        color_mode=color_mode,
        master_viewbox=master_viewbox,
        surfaces_light=surfaces_light,
        surfaces_dark=surfaces_dark,
        ink_light=ink_light,
        ink_dark=ink_dark,
        requires_light_dark_variants=requires_light_dark_variants,
        contact_sheet_check_sizes_px=check_sizes,
        favicon_viewbox=favicon_viewbox,
        favicon_ico_sizes_px=ico_sizes,
        og_card_size_px=(og_dims[0], og_dims[1]),
        og_card_surface=og_card_surface,
        readme_mark_width_px=int(readme_w_raw),
        optical_sizes_px=optical_sizes,
        mark_png_size_px=mark_png_size_px,
        lockup_size_px=lockup_size_px,
    )


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def verify_svg_file(
    svg_path: Path,
    *,
    expected_viewbox: str,
    allowed_colors: frozenset[str],
    standalone_mark: bool = True,
) -> tuple[str, ...]:
    errors: list[str] = []
    raw_text = svg_path.read_text(encoding="utf-8")
    lowered = raw_text.lower()
    if "@font-face" in lowered:
        errors.append(f"{svg_path.name}: forbidden @font-face rule")
    if "drop-shadow(" in lowered:
        errors.append(f"{svg_path.name}: forbidden CSS drop-shadow filter")

    try:
        root = ET.fromstring(raw_text)  # noqa: S314
    except ET.ParseError as err:
        return (f"{svg_path.name}: invalid XML ({err})",)

    if _local_tag(root.tag) != "svg":
        errors.append(f"{svg_path.name}: root element must be <svg>")

    actual_vb = root.attrib.get("viewBox", "")
    if actual_vb.strip() != expected_viewbox.strip():
        errors.append(f"{svg_path.name}: expected viewBox={expected_viewbox!r}, got {actual_vb!r}")

    _, _, vb_w, vb_h = parse_viewbox(expected_viewbox)
    width_attr = root.attrib.get("width", "").removesuffix("px").strip()
    height_attr = root.attrib.get("height", "").removesuffix("px").strip()
    if width_attr != str(int(vb_w)) or height_attr != str(int(vb_h)):
        errors.append(
            f"{svg_path.name}: explicit width/height ({width_attr!r}, {height_attr!r}) "
            f"must match viewBox ({int(vb_w)}, {int(vb_h)})"
        )

    if standalone_mark:
        if root.attrib.get("role") != "img":
            errors.append(f"{svg_path.name}: standalone mark missing role='img'")
        if not root.attrib.get("aria-label", "").strip():
            errors.append(f"{svg_path.name}: standalone mark missing non-empty aria-label")

    norm_allowed = frozenset(normalize_hex(c) for c in allowed_colors)

    def _walk(elem: ET.Element, *, inside_mask: bool) -> None:
        tag = _local_tag(elem.tag)
        if tag in FORBIDDEN_SVG_TAGS:
            errors.append(f"{svg_path.name}: forbidden <{tag}> element")
        now_in_mask = inside_mask or (tag == "mask")

        if standalone_mark and tag == "rect" and not now_in_mask:
            rw = elem.attrib.get("width", "").removesuffix("px").strip()
            rh = elem.attrib.get("height", "").removesuffix("px").strip()
            fill_val = elem.attrib.get("fill", "").strip().lower()
            if (
                rw in {str(int(vb_w)), "100%"}
                and rh in {str(int(vb_h)), "100%"}
                and fill_val not in {"none", "transparent"}
            ):
                errors.append(f"{svg_path.name}: standalone mark contains full-canvas background <rect>")

        attr_blob = " ".join(f"{k}={v}" for k, v in elem.attrib.items())
        if elem.text and tag == "style":
            attr_blob = f"{attr_blob} {elem.text}"
        for match in INLINE_HEX_RE.finditer(attr_blob):
            found = normalize_hex(match.group(0))
            permitted = norm_allowed | MASK_ONLY_COLORS if now_in_mask else norm_allowed
            if found not in permitted:
                errors.append(
                    f"{svg_path.name}: unauthorized hex color {found} outside palette {sorted(norm_allowed)}"
                )

        for child in elem:
            _walk(child, inside_mask=now_in_mask)

    _walk(root, inside_mask=False)
    return tuple(dict.fromkeys(errors))


def read_png_dimensions(png_path: Path) -> tuple[int, int]:
    data = png_path.read_bytes()
    if len(data) < 24 or data[:8] != PNG_SIGNATURE or data[12:16] != b"IHDR":
        raise ValueError(f"{png_path.name}: invalid PNG signature or missing IHDR chunk")
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def read_ico_dimensions(ico_path: Path) -> tuple[tuple[int, int], ...]:
    data = ico_path.read_bytes()
    if len(data) < 6:
        raise ValueError(f"{ico_path.name}: truncated ICO header")
    reserved, ico_type, count = struct.unpack("<HHH", data[:6])
    if reserved != 0 or ico_type != 1 or count == 0:
        raise ValueError(f"{ico_path.name}: invalid ICO directory header")
    if len(data) < 6 + count * 16:
        raise ValueError(f"{ico_path.name}: truncated ICO directory entries")
    dims: list[tuple[int, int]] = []
    for idx in range(count):
        offset = 6 + idx * 16
        w_byte, h_byte = data[offset], data[offset + 1]
        width = 256 if w_byte == 0 else int(w_byte)
        height = 256 if h_byte == 0 else int(h_byte)
        dims.append((width, height))
    return tuple(dims)


def verify_blind_directory(
    blind_dir: Path,
    *,
    forbidden_terms: tuple[str, ...],
) -> tuple[str, ...]:
    errors: list[str] = []
    if not blind_dir.is_dir():
        return (f"blind review directory {blind_dir} does not exist",)
    lowered_terms = tuple(term.strip().lower() for term in forbidden_terms if len(term.strip()) >= 3)
    png_files = sorted(blind_dir.glob("*.png"))
    if not png_files:
        errors.append("blind review directory contains no rendered .png plates")
    dir_str = blind_dir.name.lower()
    errors.extend(
        f"blind directory name {blind_dir.name!r} leaks forbidden term {term!r}"
        for term in lowered_terms
        if term in dir_str
    )
    for item in sorted(blind_dir.iterdir()):
        low_name = item.name.lower()
        if item.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            errors.append(f"non-image file {item.name!r} permitted to leak metadata into blind directory")
        errors.extend(
            f"blind filename {item.name!r} leaks forbidden term {term!r}"
            for term in lowered_terms
            if term in low_name
        )
    return tuple(dict.fromkeys(errors))


@dataclass(frozen=True)
class SpecConsistencyReport:
    table_ids: tuple[str, ...]
    heading_ids: tuple[str, ...]
    prompt_ids: tuple[str, ...]
    observed_ids: tuple[str, ...]
    errors: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def check_spec_consistency(spec_md_path: Path, *, require_observed: bool = False) -> SpecConsistencyReport:
    text = spec_md_path.read_text(encoding="utf-8")
    table_ids: list[str] = []
    heading_ids: list[str] = []
    prompt_ids: list[str] = []
    observed_ids: list[str] = []

    active_heading_id: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        h_match = HEADING_CANDIDATE_RE.match(stripped)
        if h_match is not None:
            cid = h_match.group(1)
            active_heading_id = cid
            if cid not in heading_ids:
                heading_ids.append(cid)
            continue

        t_match = TABLE_ROW_ID_RE.match(stripped)
        if t_match is not None:
            cid = t_match.group(1)
            if cid.upper() != "ID" and cid not in table_ids:
                table_ids.append(cid)
            continue

        p_match = PROMPT_MARKER_RE.search(stripped)
        if p_match is not None:
            cid = p_match.group(1) or active_heading_id
            if cid is not None and cid not in prompt_ids:
                prompt_ids.append(cid)

        o_match = OBSERVED_MARKER_RE.search(stripped)
        if o_match is not None:
            cid = o_match.group(1) or active_heading_id
            if cid is not None and cid not in observed_ids:
                observed_ids.append(cid)

    errors: list[str] = []
    if not table_ids:
        errors.append("specification contains no candidate summary table IDs")
    if set(table_ids) != set(heading_ids):
        errors.append(f"summary table IDs {table_ids} do not match detail section headings {heading_ids}")
    if set(table_ids) != set(prompt_ids):
        errors.append(f"summary table IDs {table_ids} do not match generation brief IDs {prompt_ids}")
    if (require_observed or observed_ids) and set(table_ids) != set(observed_ids):
        errors.append(f"summary table IDs {table_ids} do not match observed-output IDs {observed_ids}")

    return SpecConsistencyReport(
        table_ids=tuple(table_ids),
        heading_ids=tuple(heading_ids),
        prompt_ids=tuple(prompt_ids),
        observed_ids=tuple(observed_ids),
        errors=tuple(errors),
    )


def verify_assets_bundle(
    brand: BrandSpec,
    assets_dir: Path,
    *,
    slug: str,
    accent_light: str | None = None,
    accent_dark: str | None = None,
) -> tuple[str, ...]:
    errors: list[str] = []
    if brand.color_mode == "monochrome" and (accent_light is not None or accent_dark is not None):
        errors.append("accent colors are forbidden when color_mode == 'monochrome'")
    if (accent_light is None) != (accent_dark is None):
        errors.append("accent_light and accent_dark must be supplied together or omitted together")

    light_palette = {brand.ink_light}
    dark_palette = {brand.ink_dark}
    if accent_light is not None and accent_dark is not None:
        light_palette.add(normalize_hex(accent_light))
        dark_palette.add(normalize_hex(accent_dark))

    mark_png_dims = brand.resolved_mark_png_size_px
    lu_w, lu_h = brand.lockup_size_px
    lockup_vb = f"0 0 {lu_w} {lu_h}"

    def _check_png(png_path: Path, expected_dims: tuple[int, int], label: str) -> None:
        if not png_path.is_file():
            errors.append(f"missing required {label} {png_path.name}")
            return
        try:
            actual_dims = read_png_dimensions(png_path)
            if actual_dims != expected_dims:
                errors.append(
                    f"{png_path.name} dimensions {actual_dims} do not match expected {expected_dims}"
                )
        except ValueError as err:
            errors.append(str(err))

    if brand.requires_light_dark_variants:
        for variant, pal in (("dark", dark_palette), ("light", light_palette)):
            mark_svg = assets_dir / f"{slug}-mark-{variant}.svg"
            if not mark_svg.is_file():
                errors.append(f"missing required master mark {mark_svg.name}")
            else:
                errors.extend(
                    verify_svg_file(
                        mark_svg,
                        expected_viewbox=brand.master_viewbox,
                        allowed_colors=frozenset(pal),
                        standalone_mark=True,
                    )
                )
            _check_png(assets_dir / f"{slug}-mark-{variant}.png", mark_png_dims, "mark PNG")

            lockup_svg = assets_dir / f"{slug}-lockup-{variant}.svg"
            if not lockup_svg.is_file():
                errors.append(f"missing required lockup {lockup_svg.name}")
            else:
                errors.extend(
                    verify_svg_file(
                        lockup_svg,
                        expected_viewbox=lockup_vb,
                        allowed_colors=frozenset(pal),
                        standalone_mark=True,
                    )
                )
            _check_png(assets_dir / f"{slug}-lockup-{variant}.png", (lu_w, lu_h), "lockup PNG")
    else:
        single_mark = assets_dir / f"{slug}-mark.svg"
        if not single_mark.is_file():
            errors.append(f"missing required master mark {single_mark.name}")
        else:
            errors.extend(
                verify_svg_file(
                    single_mark,
                    expected_viewbox=brand.master_viewbox,
                    allowed_colors=frozenset(light_palette | dark_palette),
                    standalone_mark=True,
                )
            )
        _check_png(assets_dir / f"{slug}-mark.png", mark_png_dims, "mark PNG")

        single_lockup = assets_dir / f"{slug}-lockup.svg"
        if not single_lockup.is_file():
            errors.append(f"missing required lockup {single_lockup.name}")
        else:
            errors.extend(
                verify_svg_file(
                    single_lockup,
                    expected_viewbox=lockup_vb,
                    allowed_colors=frozenset(light_palette | dark_palette),
                    standalone_mark=True,
                )
            )
        _check_png(assets_dir / f"{slug}-lockup.png", (lu_w, lu_h), "lockup PNG")

    favicon_svg = assets_dir / "favicon.svg"
    if not favicon_svg.is_file():
        errors.append("missing required favicon.svg")
    else:
        errors.extend(
            verify_svg_file(
                favicon_svg,
                expected_viewbox=brand.favicon_viewbox,
                allowed_colors=frozenset(light_palette | dark_palette),
                standalone_mark=False,
            )
        )

    favicon_ico = assets_dir / "favicon.ico"
    if not favicon_ico.is_file():
        errors.append("missing required favicon.ico")
    else:
        try:
            ico_dims = read_ico_dimensions(favicon_ico)
            expected_ico = {(s, s) for s in brand.favicon_ico_sizes_px}
            if not expected_ico.issubset(set(ico_dims)):
                errors.append(f"favicon.ico frames {ico_dims} missing required sizes {sorted(expected_ico)}")
        except ValueError as err:
            errors.append(str(err))

    og_w, og_h = brand.og_card_size_px
    og_svg = assets_dir / "og-card.svg"
    og_palette = set(dark_palette if brand.og_surface_is_dark else light_palette) | {brand.og_card_surface}
    if not og_svg.is_file():
        errors.append("missing required og-card.svg")
    else:
        errors.extend(
            verify_svg_file(
                og_svg,
                expected_viewbox=f"0 0 {og_w} {og_h}",
                allowed_colors=frozenset(og_palette),
                standalone_mark=False,
            )
        )

    og_png = assets_dir / "og-card.png"
    if not og_png.is_file():
        errors.append("missing required og-card.png")
    else:
        try:
            png_dims = read_png_dimensions(og_png)
            if png_dims != (og_w, og_h):
                errors.append(f"og-card.png dimensions {png_dims} do not match expected {(og_w, og_h)}")
        except ValueError as err:
            errors.append(str(err))

    # Optional optical-size variants (validated only when present; never mandatory bloat)
    for opt_px in brand.optical_sizes_px:
        for suffix, pal in (
            (f"-{opt_px}-dark.svg", dark_palette),
            (f"-{opt_px}-light.svg", light_palette),
            (f"-{opt_px}.svg", light_palette | dark_palette),
        ):
            opt_path = assets_dir / f"{slug}-mark{suffix}"
            if opt_path.is_file():
                errors.extend(
                    verify_svg_file(
                        opt_path,
                        expected_viewbox=f"0 0 {opt_px} {opt_px}",
                        allowed_colors=frozenset(pal),
                        standalone_mark=True,
                    )
                )

    return tuple(dict.fromkeys(errors))
