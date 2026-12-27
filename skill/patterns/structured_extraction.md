# Pattern: Reliable Structured Extraction & Provider Guards

Distilled from `ideamachine/src/im/llm.py`, `compa-engine/internal/model`, `im-evals`, and `magicbeans`. Use these rules whenever calling LLMs for typed JSON/Pydantic payloads across OpenRouter or direct provider SDKs.

## Request boundaries

[models/roles.toml](../models/roles.toml) defines models, defaults and transport selection. Apply these rules at the outgoing request boundary.

| Request | Payload and guards |
|---|---|
| Direct Gemini API (structured generation) | Strip `google/`. Use native `responseMimeType: "application/json"` and `responseSchema`. Omit OpenRouter fields. |
| OpenRouter `/chat/completions` (including Gemini failover) | Keep the provider prefix. Send `provider.data_collection = "deny"` and `usage.include = true`. With `response_format`, always send `provider.require_parameters = true`. |
| `/decisions` (Google direct or OpenRouter) | Use the native decision payload without chat `response_format`. Omit provider fields on Google. On OpenRouter send `provider.data_collection = "deny"`. The `legion_decision_client` role sets `require_parameters = false`. |

## 1. OpenRouter Sub-Provider Pinning & Schema Portability

OpenRouter load-balances model slugs across heterogeneous backing providers that silently drop `response_format` or `reasoning` parameters unless explicitly constrained.

```json
{
  "model": "deepseek/deepseek-v4.1-flash-1214",
  "max_tokens": 32000,
  "reasoning": {"effort": "medium"},
  "usage": {"include": true},
  "provider": {
    "require_parameters": true,
    "data_collection": "deny"
  },
  "response_format": {
    "type": "json_schema",
    "json_schema": {"name": "answer", "strict": true, "schema": {}}
  }
}
```

1. **Chat provider block (`im/llm.py:257-262`):** Always send `provider.data_collection = "deny"` and `usage.include = true`; send `provider.require_parameters = true` whenever `response_format` is set (dropped only on the schema-in-prompt fallback). Under ZDR add `"zdr": true`, and for Claude IDs pin `"max_price": {"prompt": list_in, "completion": list_out}` from `PRICES` to exclude `+10%` regional uplift endpoints.
2. **Verify `:batch` Variant Capabilities:** Never assume `<slug>:batch` matches `<slug>`. In OpenRouter's catalog, `deepseek/deepseek-v4.1-flash-1214:batch` lacks `structured_outputs` while the primary slug supports it (`ars sync-models` checks this mechanically).
3. **12-Keyword Tool/JSON Schema Intersection (`compa-engine` `model.Keywords`, test-enforced):** Restrict schemas shared across OpenAI/OpenRouter, Vertex Gemini, and Anthropic to `{type, properties, required, additionalProperties: false, description, enum, items, default, pattern, minimum, maximum, maxLength}`. Avoid `minItems`/`maxItems` (enforce in post-validation), recursive `$defs`, and `oneOf`/`anyOf`.
4. **Omit `temperature` on Reasoning-First Models:** `anthropic/claude-opus-5.5`, `openai/gpt-6.1-terra`, and `openai/gpt-6.2-sol` either reject `temperature` outright (`HTTP 400`) or omit it from `supported_parameters` (causing `No endpoints found` when `require_parameters = true`). Control variance via `reasoning.effort` (`low | medium | high`) and deterministic state inputs.

## 2. Reasoning Budget Starvation & Streaming Ceilings

1. **Prevent Reasoning-Token Starvation (`MAX_TOKENS = 32000`):** OpenRouter bills and counts internal thinking tokens inside `max_tokens`. In `ideamachine` (`im/llm.py:20-22`), `max_tokens = 16000` left `deepseek-v4.1-flash` at `medium` effort no room to answer on `9/150` trial episodes. Allocate `32000` on OpenRouter; you pay only for generated tokens, and `max_tokens` stays outside `prompt_version` hashes so raising it triggers zero re-reads.
2. **Respect Non-Streamed SDK Ceilings (`CLAUDE_CEILING = 21333`):** Anthropic's Python SDK refuses non-streamed requests where `3600 * max_tokens / 128000 > 600s` (`>21,333` tokens). Keep non-streamed direct Claude calls at `<=16000` tokens or stream SSE (`Stream: true`, `StreamOptions: {"include_usage": true}`).

## 3. Edge Validation, Retry Taxonomy & Paid-Attempt Accounting

1. **Validate at the Edge, Freeze Inside:** Parse raw responses with strict Pydantic (`extra="forbid", frozen=True`) or `json.loads` against schema at the I/O boundary, then pass `@dataclass(frozen=True)` records internally. Strip ```` ```json ```` Markdown fences (`_unfenced`) on every answer, and retry malformed JSON at most **once**.
2. **Body-Level Error Inspection (`_transient_error`):** OpenRouter can return `HTTP 200` with `{"error": {"code": 502, ...}}` and no `"choices"` key when an upstream provider fails mid-route. Inspect both HTTP status and missing-`choices` body error codes:
   - *Transient (`429`, `>=500`, `URLError`, `TimeoutError`)*: backoff across `RETRY_DELAYS = (2, 8, 30)` then raise `Unavailable` so the pipeline stage halts cleanly and resumes next run.
   - *Terminal `Stop` (no retry)*: `401/402/403` (HTTP or body code), direct-Anthropic `NotFoundError`/`billing_error`, `max_tokens > CLAUDE_CEILING`, or monthly cap. An OpenRouter `No endpoints found` (`404`) re-asks once with schema-in-prompt (remove `response_format` before setting `require_parameters = false`); other 4xx raise `RuntimeError`.
3. **Never Lose Spend on Failed Retries (`im/llm.py:277-283`):** Accumulate `spent += usage.cost` across every attempt. If attempt 2 raises an exception, attach `err.cost_usd = round(spent, 6)` before re-raising so `egress_log` records real spend. Price unknown fallback slugs at `max(PRICES.values())` so budget caps fail early, never toward `$0`.

## 4. Natural-Boundary Chunking & Cache-Friendly Concurrency

- **Chunk at Silence/Turn Seams, Not Byte Offsets:** Split long streams at pause boundaries (`<=300s` ASR windows, `60s` silence episode gaps) and measure extraction yield per time decile (`C7`) to catch lost-in-the-middle drops on `>30m` monologues.
- **Keep Prefix Caches Warm Before Fanning Out:** Sequential or low-concurrency workers (`<=8` parallel tool calls in `compa-engine`) with `cache_control: {"type": "ephemeral"}` on the static system prompt capture `90–95%` input discounts after call 1, whereas cold 50-way parallel bursts pay `1.25x` cache-write fees on every concurrent request before the first cache entry commits.
