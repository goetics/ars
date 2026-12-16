# Cold-Context Audit: Bounded Egress, Redaction & Workspace Safety

Distilled from `compa`, `compa-engine` (`internal/redact`, `internal/collect`, `engine/barred.go`, `internal/expert/names.go`), `hearsay`, and `magicbeans`. Run in a **fresh cold-context session** (`adversarial_auditor`, `high`/`xhigh` effort).

## Drop-In Auditor Prompt

> Act as an adversarial security and data-egress auditor in a cold session. Trace every path from disk, shell, database, and configuration to outbound network calls and Git tracking. Verify fail-closed egress gates, line-preserving secret scrubbing (including nested/encoded payloads), read-only filesystem/process confinement, `.gitignore` anchoring, and zero proprietary or secret leakage.

## Gate 1 — Fail-Closed Egress Tiers & Deferred Initialization

- [ ] **Default `local_only` Egress:** When `maxEgressClass` (or equivalent egress config) is unset, the system defaults to `local_only` (`0`) and refuses external network providers (`OutcomeEgressRefused`).
- [ ] **Pre-SDK Gate Execution (`companionGate` + `deferredProvider`):** Egress class and re-read barred-account checks run before every model call (main loop, consult, batch ledger, statement editor, reviewer, resend) *before* lazy `deferredProvider` SDK initialization or API key env reads. Knowledge-base lookups bypass `maxEgressClass` in `compa-engine` (always redacted under `internal_network`, refused if `Holds` finds residue, barred-checked only when case-derived) — verify whether your threat model requires tightening this.
- [ ] **Non-Overridable Barred Accounts:** Account numbers live strictly in out-of-prompt metadata (`meta`), never in evidence blobs, prompts, or error strings. Barred-account list matches fail closed with zero override; unchecked cases (unreadable list/meta or missing account) fail closed until an engineer per-case override; directory-only sessions without account metadata are refused with no override whenever a barred list is configured.

## Gate 2 — Line-Preserving Typed Redaction & Residual Refusal

- [ ] **Comprehensive Secret Coverage (`secrets-5`):** Outbound payloads to `internal_network` and `external_provider` scrub PEM keys, JWT/`sha256~`/Bearer tokens, URL userinfo passwords, pull-secret `"auth"` fields (including escaped quotes), kubeconfig client certs/keys, AWS `AKIA`/`ASIA` keys, and single/multi-line YAML `|`/`>` secret block scalars (even when prefixed by `grep` `file:line:` headers), without over-redacting metadata keys (`*name`, `*ref`, `*path`, `*ttl`, `*count`, `*url`).
- [ ] **Recursive `data:` Payload Decoding:** Scrubber URL-decodes and base64-decodes inline `data:` URIs (such as machine-config / Ignition blobs) and replaces the entire payload if any decoded inner content matches a secret rule.
- [ ] **1:1 Line Preservation & Post-Scrub `Holds` Check:** Multi-line redactions preserve exact newline counts (`keepLines = true`) so `[eN:line]` citations match local evidence lines 1:1. After scrubbing prompt, tool args, and tool results, a residual `Policy.Holds` scan aborts the request (`ErrEgress`) if any secret pattern remains.

## Gate 3 — Read-Only Collection & Subprocess Sandboxing

- [ ] **In-Process Root Confinement (`os.OpenRoot`):** Artifact readers open files with `O_RDONLY|O_NONBLOCK` (refusing FIFOs, device nodes, and `>40` symlink hops or escapes), enforce decompressed-byte stream ceilings (preventing `.gz`/`.zst` zip bombs), and block deployment-supplied `CredentialFiles` suffixes (including `.gz`) *before* opening bytes. **Verify `argv` commands cannot reach `CredentialFiles` paths** (`compa-engine` does not check sandboxed `argv` against `CredentialFiles`; add `bwrap` denies or rely on egress redaction).
- [ ] **Shell-Free `argv` & Namespace Sandbox:** External tools execute via direct `argv` arrays (never `sh -c`), enforce whole-token `{{param}}` substitution (rejecting `"--flag={{param}}"` string splicing at load time), block code-exec/write flags (`find -exec/-delete/-fprint*`, `awk system()/pipes/>`, `sed -i/e/w/r`, `xargs`), and run inside unshared namespaces (`bwrap --unshare-all`, `0000` cover nodes over local state dirs, `prlimit --as=` memory cap). Human `!` shell escapes never auto-ingest output without explicit piping.

## Gate 4 — `.gitignore` Anchoring & Packaging Traps

- [ ] **Anchored `/data/` and `/artifacts/`:** Verify `.gitignore` anchors root output directories (`/data/`, `/artifacts/`). Unanchored `data/` silently ignores `src/<pkg>/data/` modules and breaks clean checkouts with `ModuleNotFoundError` (`magicbeans` Defect 1.5).
- [ ] **Local State & Encrypted Secret Hygiene:** Verify `.gitignore` traps `.env`, `.env.*`, `config.toml`, `go.work`, `go.work.sum`, `/.compa/`, `*.db*`, `*.sqlite*`, `*.duckdb*`, `kubeconfig`, `*.kubeconfig`, and `*.local`. If SOPS (`*.sops.yaml`) is used, verify `encrypted_regex: '.*'`, zero plaintext comments, and `ENC[...]` on every non-null/non-empty scalar.

## Gate 5 — Zero Proprietary, Hostname, or Model-Lock Leakage

- [ ] **Repository Leak Scan (`goetics validate`):** Zero real API keys, non-`example.com` emails, `/home/<user>` or `/Users/<user>` paths, RFC1918/Tailscale IPs or hostnames, internal corporate URLs, URL userinfo credentials, customer ticket/account IDs, or proprietary employer product nouns appear in the working tree (audit Git history separately; `goetics validate` scans working files only). Domain knowledge-pack manifests (`expert.yaml`/`catalog.yaml`) contain zero model/provider/harness tokens (`namesHarnessOrModel`).
