# Blueprint: Bounded Diagnostic Harness

Distilled from `compa`, `compa-engine`, and enterprise composition wrappers. Use this architecture whenever an agent investigates large diagnostic archives, logs, or multi-party cases where raw tool output would rot the context window, leak secrets, or induce root-cause guessing.

## 1. Three-Tier Context Topology

Never mix raw diagnostic output, working conversation history, and static domain playbooks in one mutable prompt buffer.

```mermaid
flowchart LR
  A["Raw Artifacts & Shell Ingest"] --> T1["Tier 1: Content-Addressed Store<br/>SQLite + SHA-256 .zst Blobs"]
  T1 -- "<=400 lines / 16 KiB excerpt<br/>+ companion_exposures log" --> T2["Tier 2: Prefix-Cached Conversation<br/>main | consult | ledger | editor | review"]
  T3["Tier 3: Read-Only Knowledge Packs<br/>1-line index -> lazy read_reference"] --> T2
  T2 --> G["Egress & Line-Preserving Redaction Gate"]
  G --> LLM["External or Internal LLM"]
```

1. **Tier 1 — Immutable Evidence Store (`.compa/case.db` + `blobs/sha256/<xx>/<sha256>.zst`):**
   - Persist every tool output, comment fetch, and manual shell pipe (`<cmd> | harness in "question?"`) as a zstd-compressed, SHA-256-verified blob before the model sees a byte.
   - Assign monotonic short IDs (`e1`, `e2`, …) that never reset across turns or compactions.
   - **Bounded Excerpt Gate (`engine/companiontools.go`):** Return only `eN · <tool> · <lines>, <bytes>`, any early-stop provenance (`timeout`, `match_limit`, `output_cap`), and at most **400 lines / 16 KiB** with `[lines 1–N of M shown; read on with evidence_read eN from N+1]`. Paged `evidence_read` / `evidence_grep` calls view the stored blob (`<=400 lines / 64 KiB`, `2,000 B/line`) without duplicating blobs.
   - **Line-Exact Exposure Tracking:** Record every `(message_id, eN, start_line, end_line)` actually sent in `companion_exposures` so post-turn checks can reject citations to unread lines.
2. **Tier 2 — Byte-Stable Prefix Conversation + Forked Sub-Loops (`internal/companion/`):**
   - Lock prompt prefix ordering: *(1)* byte-identical system prompt + 1-line pack index (`<=160` chars/pack), *(2)* static tool schema table (never mutated when packs load), *(3)* once-written `Case Block` (`<=64 KiB` inline items, deterministic currency inventory `current | outdated | duplicate | uncertain`, newest 5 comments digested, older comments as 1-line `eN` stubs), *(4)* append-only `# Case update` turns with explicit `cache_break` markers.
   - Run noisy sub-tasks in separate SQLite conversation kinds:
     - `consult(pack, question)`: forks the cached prefix, runs an isolated multi-tool sub-loop, stores the full transcript in SQLite, and returns **only** the synthesized answer to `main`.
     - `ledger`: batches `<=25` unread comments on a cheap/internal profile into `[ask] | [commit] | [report] | [provide]` state transitions (`open -> answered|ruled_out`, `pending -> done|dropped`), injecting only compact deltas into `main`.
   - **LLM-Free Ranked Compaction (`engine/ranked.go`):** Above `150k` tokens, start a linked conversation reloading the Case Block, full Ledger, epistemic Handoff, and top `<=12` items (`<=24 KiB`) scored deterministically (`pointed=5.0`, `pinned=4.0`, `cited=3.0`, `returned=1.0`, decayed by `0.85^turn_age`).
3. **Tier 3 — Read-Only Curated Knowledge Packs (`internal/expert/`):**
   - Embed versioned `fs.FS` bundles. `load_expert(id)` pins the pack SHA-256 into session state, appends `analyst.md` and 1-line reference summaries once, and serves `references/*.md` lazily via `read_reference` (refusing repeat reads in the same conversation). Never store reference docs as case evidence.

## 2. Fail-Closed Egress & Line-Preserving Redaction Gate

1. **Ranked Egress Classes (`engine/companion.go`):** Default `maxEgressClass` to `local_only` (`0`), below `internal_network` (`1`) and `external_provider` (`2`). Wrap model clients in a `deferredProvider` that runs the egress and barred-account gate (`engine/barred.go`) **before** initializing provider SDKs or reading API key env vars. Barred accounts fail closed (`OutcomeBarred`) with no override; directory-only sessions without account metadata fail closed whenever a barred list is active.
2. **Read-Only Confinement (`internal/collect/`):** Access artifacts through `os.OpenRoot` (`O_RDONLY|O_NONBLOCK`, refusing FIFOs/devices, max 40 in-root symlink hops) with compiled-in `CredentialFiles` suffix exclusions (`kubeconfig`, installer states, `.gz` variants) blocked before open. Execute external binaries via shell-free `argv` allowlists inside unshared namespaces (`bwrap --unshare-all`, `0000` cover nodes over `.compa`, `prlimit --as=` memory cap).
3. **Line-Preserving Typed Scrubber (`internal/redact/redact.go`):**
   - Scrub outbound prompts/results on every `internal_network` and `external_provider` call into typed placeholders (`[REDACTED:private_key|token|password|pull_secret|credential|cloud_credential|secret]`), recursively decoding base64/URL-encoded `data:` payloads.
   - Set `keepLines = true` on multi-line PEM and YAML block scalars (emitting placeholder on line 1 + empty newline-preserving lines, retaining `grep` `file:line:` prefixes) so `[eN:line]` citations stay 1:1 aligned with unredacted local blobs.
   - Run a post-scrub `Policy.Holds` residual pass; any remaining match aborts with `OutcomeEgressRefused`.

## 3. Five-Gate Epistemic & Falsification Lifecycle

1. **Non-Diagnostic Epistemic Contract:** Ban certainty/diagnosis terms (`root cause`, `confirmed`, `proven`, `likely`, `culprit`) in the model's own voice. Partition claims into **Observed** (`[eN:line]` direct output), **Attributed** (named speaker + their stated certainty; user reports are *attributed*, never *observed*), and **Inferred** (exploratory leads requiring *(a)* supporting evidence, *(b)* strongest competing explanation, and *(c)* the discriminating read-only check).
2. **Pre-Call Settlement Framing (`engine/callframe.go`):** Wrap every evidence tool with a mandatory 1-line `question` (`<=300` chars, ending in `?`, naming what the read settles) and `answers: [{item, answer}]` recording what prior `eN` reads settled. Deterministically flag vague, repeated, or imperative (`"Read foo.log"`) questions and uncited reads (`engine/trajectory.go`).
3. **Hard Loop Budgets:** Enforce `OpeningBudget = 8` tool calls, `DefaultBudget = 40` calls (`<=8` concurrent), `TokenBudget = 400k` weighted input tokens (`0.1x` cache-read weight), and periodic output-repetition loop termination (`OutcomeOutputLoop`).
4. **Zero-LLM Deterministic Answer Check (`engine/check.go`):** Before rendering any turn, synchronously verify `[eN:A-B]` existence and exposure in `companion_exposures`, ground every backtick code span and output block against exposed lines (`Closest` word-overlap fallback), evaluate inline arithmetic/comparisons (`engine/arithmetic.go`), and flag unsourced CLI binaries/flags or own-voice causal claims.
5. **Cold Editor, Cross-Family `/review` & Human Span Verdicts (`engine/editor.go`, `reviewer.go`, `verdict.go`):** Verify numbered statements (`s1..sN`) against quoted cited lines only (zero conversation history) in a `<=45s` `editor` call (`clean | corrected | flagged | revised | unchecked`), run on-demand cross-family `/review` for competing alternatives, and feed human `unsupported`/`incorrect` span verdicts back into `main` as `KindVerdict` falsifications.
