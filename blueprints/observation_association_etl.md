# Blueprint: Utterance-to-Graph Observation & Association ETL

Distilled from `hearsay`, `corral`, `ideamachine`, and `im-evals`. Use this architecture for multi-stage pipelines that ingest noisy continuous streams (audio, transcripts, logs, notes), extract atomic observations, cluster recurring points, and maintain a human-governed knowledge graph without $O(N^2)$ spend blowups or retrieval-anchor drift.

## 1. End-to-End Stage Topology & Hard Seams

```mermaid
flowchart LR
  H["Stage 0: Local Capture & Attribution<br/>raw bytes -> JSONL + index.json + forgotten.json"] --> Q["Stage 1: Resource Queue<br/>coalesced keys + held burst windows"]
  Q --> S["Stage 2: REPEATABLE READ Import<br/>uuid5 segment IDs + tombstone cascade"]
  S --> E["Stage 3: Extraction + Step-0 Code Checks<br/>C1 exact quote, C3 speaker bounds"]
  E --> L["Stage 4: Frozen-Anchor Clustering & Graph<br/>top-10 >=0.65 pairs -> Noul screen -> LLM judge"]
```

## 2. Stage Contracts & Invariants

### Stage 0 — Raw-Rebuild Capture & Dual-Revision Stream (`hearsay`)
- **Immutable Raw First:** Write uploaded bytes verbatim to disk before parsing. Rebuild working state from raw inputs and apply diffs in one transaction so bug fixes and retrospective tags replay cleanly. Keep raw audio on private hardware; publish text-only streams downstream.
- **Precision Over Coverage in Attribution:** Combine orthogonal signals (enrolled voice cosine similarity, physical mic/call channel loudness, within-conversation diarization inheritance). Leave ambiguous turns `unknown` rather than guessing.
- **Atomic Dual-Revision Contract (`docs/stream.md`):** Write `<conversation_id>.jsonl` via temp-file + atomic `rename` *before* updating `index.json`. Expose two hashes per item:
  1. `revision` (16-hex SHA-256 of file bytes): detects concurrent rewrite races and triggers consumer re-import.
  2. `transcript_revision` (hash of times, index, text, diarized speaker, confidence, left-out turns — **excluding** who the speaker maps to): proves utterance boundaries are unchanged when only speaker attribution or filing tags change.
- **Append-Only Deletion Signal (`forgotten.json`):** Never infer deletion from missing IDs (which indicate boundary restructuring). Publish `{forgotten_at, start, end, conversation_id, utterance_ids, reason}` append-only; consumers match by time and purge overlapping spans immediately.

### Stage 1 — Event-Driven Held-Burst Scheduling (`corral`)
- Replace fixed wall-clock crons (`:00`, `:30`) with pull-based capability workers (`needs = ["gpu"]` / `["nas"]`), aging priority (`effective = priority + waited_s / aging_s`), idempotent coalescing `key`s (ten arrivals in one minute coalesce), and `then` follow-on job specs.
- **Held Jobs for Batch Efficiency (`wait_seconds` + `quiet_seconds`):** Hold downstream batch stages while any queued/running upstream job lists the stage's `key` in its `then` chain or while burst arrivals are younger than `quiet_seconds` (bounded by fixed `created_at + wait_seconds`; coalescing resets `quiet_seconds` only). When foreign `nvidia-smi` compute processes occupy VRAM, workers drop `gpu` from new offers without preempting running jobs.

### Stage 2 — Attribution-Invariant Identity & Cascading Forgetting (`ideamachine/pipeline.py`)
- Execute stream import, tombstone purging, and episode segmentation inside **one** `REPEATABLE READ` transaction guarded by `pg_advisory_xact_lock`.
- **Decouple Content Identity from Annotations:** Compute `segment_id = uuid5(conversation, start, end, text)` with speaker fields updated in place (`importer.SPEAKER_FIELDS`); re-transcribed segments link old→new IDs via `source_supersessions`. Relabeling a speaker never invalidates segment identity or triggers duplicate LLM extraction spend.
- **Complete Tombstone Cascade (`_purge_tombstoned`):** Store `segment_ids` arrays on every derived table from its first migration. On forget, recursively delete derived observations, clusters (including merged-in IDs), digests, edge verdicts, feedback events, and lens pins; set `egress_log.payload = NULL` while retaining `segment_ids` so `forgotten --sent` can audit historical external egress.

### Stage 3 — Version-Locked Extraction & Step-0 Deterministic Gate (`extract.py`, `capture_checks.py`)
- Hash `(prompt_text, json_schema, model_slug, effort[, review tuple])` into a 16-hex `prompt_version` (`extract.prompt_version`; other stages use 12-hex `llm.version`; `max_tokens` excluded). Apply new versions only to new or modified inputs; re-processing historical archive items requires an explicit operator gate (`reread`) and respects a hard `monthly_cap_usd` checked against `egress_log` before every call.
- **Single Condensation + Code-Verified Fidelity:** Avoid multi-layer paraphrase chains (`quote -> reading -> gist -> statement`), which compound hedge loss and attribution laundering (`im-evals` teardown §4). Extract **one** verbatim `quote` + **one** direct `gist`, and enforce zero-cost deterministic checks before accepting output:
  - `C1`: `quote` is exact after whitespace normalization only (track case/punctuation-insensitive matches separately to expose drift).
  - `C3`: `quote` lies strictly inside contiguous lines belonging to the target speaker.
  - `C4` / `C7`: strip speaker-prefix boilerplate and monitor captures per 10 minutes by episode position for lost-in-the-middle drops.

### Stage 4 — Frozen Retrieval Anchors & Bounded Graph Association (`observations.py`, `connect.py`)
- **Observation Deduplication & Recurrence:** Join a capture to an observation by segment descent + `quote_score >= 0.4` against **every** existing capture (not any — stitched `...` quotes chain). Count recurrence only across distinct conversations or `>= 30` minutes apart within one conversation (`others_cap = 4`), never raw capture count.
- **Frozen Cluster Anchor (`im-evals` teardown-3 §3):** Write a cluster's canonical statement **once** (mutable only on human edit). Rewriting and re-embedding the canonical statement on every new member creates a moving retrieval anchor that hedges toward narrow phrasing and spawns duplicate clusters.
- **Top-K Bounded Nomination + Calibrated Pre-Screen:** Never run an LLM judge over $O(N^2)$ pairs, and never trust raw cosine floors alone (`>= 0.70` missed 55% of human edges in `im-evals` B4). Nominate pairs with `cosine >= 0.65` **and** in either node's top-10 neighbors (~10 pairs/new node, ~77% human edge recall), drop pairs with `P(belongs) < 0.39` via `calibrated_atomic_screener` (removes 41–50% of pairs at `$0.00003/pair`; failed held-out bar 1/22, adopted by decision), judge survivors with `dense_chart_vision` (`openai/gpt-6.1-terra`, low effort), and route `same` verdicts to a human `merge_review` table rather than auto-merging. Expose read-only `pub.*` views (`im_reader`) and separate web-app feedback inserts (`lattice_app` on `pub.feedback_events`).
