# Graphs and constraint DAGs

## 1. Four decisions

Treat the thresholds below as theoretical screens. Replay the same cases against each candidate with fixed
inputs, budgets and scoring. Record observed results separately. Keep the simplest option that passes.

### Constraint DAGs

- **Null** — Scan a flat list of prerequisites and vetoes. Check every applicable rule before dispatch.
- **Lean** — Index dependencies in SQLite. Query both directions to find blockers and affected work.
- **Full** — Materialize derived edges only above 500 items or when live replay shows reverse misses.
  Rebuild from verified inputs and compare the affected set against the flat scan.
- **Kill** — Reject silent bypass of any prerequisite or veto. Hold dispatch on cycles, missing evidence
  or incomplete checks. Preserve the error and the existing budget.
- **Example** — A revoked approval blocks release and invalidates its dependent publication plan.
  Replay the revocation and check that both appear in the reverse lookup.

### Code navigation

- **Null** — Use ripgrep to locate names and inspect definitions and callers.
- **Lean** — Build an ephemeral Tree-sitter symbol graph and rank neighbors with personalized PageRank
  seeded by the query symbols. Check ambiguous references against compiler SCIP output.
- **Full** — Evaluate compiler SCIP on the exact revision before persisting a symbol index.
  Bind targets to the revision and invalidate them on source or build changes.
- **Kill** — Reject stale targets. Skip persistence if Lean reaches ≥95% of Full recall on the same
  labeled queries. Count resolved targets at the same retrieval depth.
- **Example** — Trace a renamed handler through an import alias. Verify the call resolves to the
  new definition and the old location disappears after the rename.

### Passage retrieval

- **Null** — Start with BM25 via FTS5, dense retrieval and cross-encoder reranking. Freeze this baseline.
- **Lean** — Expand the top passages by one verified link and rerank within the same context budget.
- **Full** — Seed personalized PageRank (PPR) from retrieved passages. Preserve original passage IDs,
  text and citations through graph expansion. Rerank the resulting passages.
- **Kill** — Require ≥10 percentage points of multi-hop binary pass gain, ≤2 points of fact loss,
  ≤3× indexing cost and ≤2× p95 latency versus baseline. Also require higher multi-hop binary pass
  than Lean. Reject Full if any screen fails or lacks measurements.
- **Example** — Link a dated policy amendment to its original clause. Score a binary pass only when
  the answer gives the correct effective date and cites both passages. Track single-fact accuracy separately.

Han et al. arXiv:2502.11371 Tables 1–2 report temporal F1 of 30.70 for RAG and 49.91 for HippoRAG 2,
and null F1 of 96.01 for RAG and 85.71 for HippoRAG 2. These measured F1 scores are distinct from
binary pass rates. Run the local replay to evaluate the proposed screens.

### Agent control

- **Null** — Use a bounded tool loop with explicit stop conditions and limits on calls, time and spend.
- **Lean** — Wrap the loop in a deterministic outer safety FSM. Persist an operation ID, authorization,
  budget reservation and intent before each effect. Record the outcome and charge durably.
- **Full** — Add durable checkpoints for dependent effects. On recovery, reconcile pending operations
  against receipts by operation ID. Reuse the ID for safe retries and hold ambiguous outcomes.
  Keep frontier models free to plan within the guard. Avoid brittle micro-node prompt DAGs.
- **Kill** — Reject unsafe effects, duplicates, lost charges, false success or unbounded retries.
  Preserve errors and remaining budgets across restarts. Require evidence of completion before success.
- **Example** — A tool times out after submitting a job. Look up the original ID, settle the charge
  once and resume from the receipt. Hold if the outcome is unknown.

## 2. Solo and local storage

Use SQLite WAL with STRICT adjacency tables. Verify journal mode is WAL. On every connection outside
a transaction, set PRAGMA foreign_keys = ON and verify it returns 1. Set synchronous = FULL and
verify it returns 2. Fail closed on mismatch. Use BEGIN IMMEDIATE to serialize writes. Commit the
nodes, edges, invalidation and generation together or roll back and preserve the error.

```sql
CREATE TABLE node (
  scope_id TEXT NOT NULL,
  id TEXT NOT NULL CHECK(length(trim(id)) > 0 AND trim(id) = id),
  provenance TEXT NOT NULL,
  status TEXT NOT NULL,
  PRIMARY KEY (scope_id, id)
) STRICT;
CREATE TABLE edge (
  scope_id TEXT NOT NULL,
  src TEXT NOT NULL,
  dst TEXT NOT NULL,
  kind TEXT NOT NULL,
  provenance TEXT NOT NULL,
  status TEXT NOT NULL,
  CHECK(src <> dst),
  PRIMARY KEY (scope_id, src, dst, kind),
  FOREIGN KEY (scope_id, src) REFERENCES node(scope_id, id),
  FOREIGN KEY (scope_id, dst) REFERENCES node(scope_id, id)
) STRICT;
CREATE INDEX edge_reverse ON edge(scope_id, dst, src);
```

Store prerequisite → dependent. Check for a path back to the source before adding a dependency.
The self-edge check alone cannot detect longer cycles. Use WITH RECURSIVE UNION on vertex ID
alone for reachability so revisits deduplicate. For bounded paths use UNION ALL with a per-path
visited guard, a depth bound and a visit budget. Track exact IDs to avoid substring collisions.

Build disposable petgraph or rustworkx projections from one committed generation. Pin scope and
generation for the query. Discard stale projections and recheck authoritative state before effects.

Physical erasure requires more than deleting rows. Enable secure_delete before deletion and use
VACUUM to rebuild the database. Enable FTS5 secure-delete separately for shadow blocks. Checkpoint
with WAL truncation and verify completion. Account for snapshots, exports and backup retention.
These steps cannot guarantee erasure from storage media or surviving copies.

Exclude these engines under solo gates.

- Kùzu was archived in October 2025. CozoDB has been dormant since December 2024.
- Neo4j Community requires GPL-3.0 and a JVM daemon.
- FalkorDB requires SSPL-1.0 OR AGPL-3.0-only and a daemon.

Sources for storage and queries include SQLite WITH, WAL, PRAGMA, VACUUM and FTS5 §6.13.

## 3. Closure and invalidation

Quarantine llm_proposed bridges and contradicts edges from scheduling, veto and invalidation
closures. Require independent verification before promotion. Use explicit verified edge kinds
for each operation and reject unknown status or provenance.

Filter by scope_id and exclude superseded or invalidated nodes before recursion. Apply the
filters to the seed and both endpoints of every eligible edge. Use LIMIT inside the recursive
CTE to enforce visit budgets. Reserve a sentinel row to detect overflow within the budget.
Hold the effect on incomplete traversal and preserve the error.

Never truncate mandatory invalidation. Capture the affected closure from the prior verified
generation before retiring nodes or edges. Include newly affected paths. If the budget runs out,
block use of the affected scope until the full closure is processed. Never publish partial success.

Use a Salsa-style hash cutoff only on unchanged verified branches with identical support, scope,
sensitivity, expiry and policy. Compare canonical outputs and all five fields. Propagate every
other changed path, including a second path to a node reached through an unchanged branch.
