# Blueprint: Git-Diffable Knowledge Pack Specification

Distilled from `compa-experts`, `compa-engine/internal/expert`, and enterprise v3 pack authoring pipelines. Use this specification to package domain troubleshooting, operational runbooks, or audit rules as deterministic, model-agnostic, Git-diffable bundles.

## 1. Strict Split: Data-Collection Catalogs vs. Interpretive Experts

Separate *how raw facts are extracted* from *how facts are interpreted* so multiple domain packs share tested collectors without duplicating parsers.

```text
routing/
  keys.yaml              # Canonical routing keys, aliases, and component mappings
  library.yaml           # Deterministically compiled routing index (--revision gated)
catalogs/<pkg>/          # DATA COLLECTION ONLY (interpretation forbidden)
  catalog.yaml           # metadata {id, version}, captures [{kind, marks, identity}], tests
  tests.yaml             # Typed deterministic pipelines (<catalog.id>.<tool>)
  fixtures/<tool>/       # cases.yaml + synthetic root/ tree (RFC3339 modified timestamp)
experts/<pkg>/           # INTERPRETATION & FALSIFICATION GUIDANCE
  expert.yaml            # metadata {id, version, summary <=160 chars}, routing, catalogs, references
  scope.yaml             # scope statement, retains[], boundaries[{key|name, when, source}]
  analyst.md             # Compiled marker-free operational & negative-inference guidance
  references/*.md        # Lazy deep-dive docs (warn >32 KiB, hard-refuse >64 KiB)
authoring/<kind>/<pkg>/  # OUT-OF-BAND PROVENANCE TREE (excluded from runtime bundle)
  *.src.md               # Prose annotated with paragraph unit IDs {#n42}
  citations.yaml         # 12-hex SHA-256 unit/tool digests + commit-pinned upstream support
```

- **Confinement & Size Ceilings (`internal/expert/load.go`):** Enforce `<=2,000` files, `<=4 MiB`/file, `<=32 MiB`/pack, max depth `16`, zero symlinks or `..` segments, and deterministic tree SHA-256 over sorted `relPath \x00 size \x00 content`.
- **Catalog Purity:** Forbid `analyst`, `references`, `routing`, `mcp`, and `interpret` fields in `catalog.yaml`. Capture `identity` tools execute LLM-free during inventory scan to emit target identity, capture timestamps, and collection errors.
- **Explicit Tool Imports:** `expert.yaml` must import catalog tools explicitly (`catalogs: [{id, version, tools: [short_name]}]`); ban wildcards so pack surface area is auditable in diff.
- **Model-Agnosticism Gate (`internal/expert/names.go`):** Tokenize every manifest (`expert.yaml`/`catalog.yaml`) key and string on non-alphanumeric and letter/digit boundaries (`gpt4o`, `Gemini_4`, `claude`) and reject any manifest naming model families, LLM providers, or coding harnesses.

## 2. `Trigger -> Precondition -> Deterministic Check -> Falsification` Contract

Every investigative check in `tests.yaml` executes four ordered phases:

1. **Trigger (`routing/library.yaml` + `spec.routing.signals`):**
   - Match ticket/environment routing keys, aliases, and components deterministically before Turn 1.
   - Evaluate `signals` over tri-state facts (`observed`, `known_absent`, `unknown`). **Critical invariant:** `present: false` matches *only* `known_absent`, never `unknown` (a missing or truncated archive must never trigger an absence rule).
   - Check capture `marks` (`<=5` directory depth, `<=50,000` entries) to annotate tools whose underlying artifact bundle was not collected.
2. **Precondition (`internal/collect/runtest.go`):**
   - Validate typed parameters (`string | integer | number | boolean`, `enum`, `pattern`, `min/max`, `maxLength`).
   - Check `preconditions: [{exists: "path/{{param}}"}]` inside the read-only root (respecting `CredentialFiles` exclusions). Missing paths or unallowlisted binaries return `status: unavailable` (`reason: "precondition: <path> does not exist in the artifacts"`) without running the pipeline.
3. **Deterministic Check (`tests.yaml` `run`):**
   - Execute `1..16` read-only pipeline stages using in-process primitives (`find`, `grep`, `read`, `jq`, `yq`, `logs.window`, `logs.count`, `aggregate`, `diff`, `archive.list`) or sandboxed `argv` arrays (`argv[0]` must be literal and listed in `spec.binaries`).
   - Require whole-token `{{param}}` substitution (`argv: ["bin", "--node", "{{node}}"]`); reject string interpolation (`"--node={{node}}"`) at pack load time to eliminate flag/shell injection.
   - Sort walked paths lexically and record explicit `Stop` reasons (`timeout`, `match_limit`, `output_cap`, `read_bound`) with unreached file counts.
4. **Scoped Falsification (`interpret: analyst.md#anchor`):**
   - Pair every tool with bounded negative-inference rules in `analyst.md`:
     - *File listing != execution state* (shows what was collected, not what ran).
     - *Static config != live config* (shows what was written on disk, not applied in memory).
     - *Client error != peer root cause* (shows what the caller observed, not why the peer failed).
     - *`unavailable` or `truncated` != clean* (requires narrowing parameters or requesting the missing capture).
   - Compile cross-pack handoffs from `scope.yaml` (`boundaries[].when`) so an agent cannot hand off to an adjacent specialty without first establishing that specialty's entry mechanism.

## 3. Paragraph-Level Provenance, Fixture Locking & CI Gates

1. **Stale-Edit Digest Trap (`citations.yaml`, enterprise wrapper):**
   - In `authoring/`, end every paragraph, list item, and code block in `*.src.md` with an inline unit ID `{#n42}`.
   - Record each unit's 12-hex SHA-256 normalized text digest and `kind`:
     - `claim`: requires typed `support` (40-hex upstream Git commit SHA + source path/line verified within `±10` lines by `quotecheck`, catalog tool ID, or dated engineer verification).
     - `guidance`: requires explicit `rationale`.
     - `todo`: fails CI unconditionally.
   - Editing any prose mutates its 12-hex SHA-256 digest and fails CI until its citation is re-verified. Strip-compile marker-free `analyst.md` and `references/*.md` and assert byte-for-byte freshness in CI.
   - Hash each catalog tool's `tests.yaml` + `cases.yaml` (`ToolDigest`) so assumption records (`layout | fields | semantics | collector | fixtures`) invalidate whenever pipeline stages change.
2. **Comment-Preserving Fixture Locks (`cases.yaml`):**
   - Apply a fixed RFC3339 `modified` timestamp to temporary fixture copies before running tests (Git strips file mtimes).
   - Commit expected `{status, truncated, reason, output}` per case (`ok`, `unavailable`, and `failed` paths); `--update` rewrites outputs in place while preserving YAML comments for clean `git diff`.
3. **Merge-Base Version Gate (`compa expert versions`):** Diff each pack directory against `merge-base(HEAD, origin/main)` (or `HEAD~1` at merge-base) in CI and fail if any non-top-level-Go pack file changed while `metadata.version` is unchanged.
