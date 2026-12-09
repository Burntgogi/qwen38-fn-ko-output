# Configuration, Request API & Telemetry (`qwen38-fn-ko-output`)

Full operator environment variables, per-request API schema (including legacy `ko_output_policy` compatibility), verification commands, and license notices moved out of the main [README](../README.md).

## Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `STRATA_LANG_POLICY_STATE` | *(required)* | Path to state file (`on` / `off`). Toggled without restart via `release.py enable` / `disable`. |
| `STRATA_KO_POLICY_STATE` | *(legacy fallback)* | Checked automatically if `STRATA_LANG_POLICY_STATE` is unset. |
| `STRATA_Q4LP_DIR` | *(required)* | Directory containing compiled `.q4lp` tables (`$RUNTIME/tables`). |
| `STRATA_Q4LP_MTHR` | `2.0` | Target-language logit boost delta when a forbidden script token spikes above `max_valid + margin`. |
| `STRATA_Q4LP_MARGIN` | `0.5` | Margin threshold before MTHR triggers (`max_forbid > max_valid + margin`). Preserves normal English technical terms. |
| `STRATA_DEFAULT_PROFILE` | *(unset)* | Optional operator prior for pure-Latin tool/wrapper turns (e.g., `ko-open`: allows `Hang+Latn`, blocks Han, disables MTHR). |
| `STRATA_LANG_TELEMETRY_LOG` | *(unset)* | Optional path to append privacy-safe routing metadata JSONL (zero prompt text, zero user content). |
| `STRATA_Q4LP_INJECT_DIRECTIVE` | `0` (`off`) | Opt-in legacy `messages[0]` directive prepend in `auto` mode. Keep `0` (default) to preserve KV prefix caches. |

## Per-Request Control & Backward Compatibility

### Modern Multilingual API (`language_policy`)

```json
{
  "language_policy": {
    "mode": "strict",
    "target": "ko",
    "preserve": ["東京", "累计"],
    "allow_structured": true
  }
}
```

- `mode`: `"auto"` (default) | `"strict"` | `"off"`
- `target`: explicit profile (`ko`, `ko-cjk`, `en`, `de`, `fr`, `es`, `pl`, `vi`, `sr-Latn`, `ru`, `uk`, `sr-Cyrl`, `ru-strict-script`, `ja`, `zh-Hans`, `zh-Hant`)
- `preserve`: list of foreign-script literals dynamically allowlisted in `lang_allow`
- `allow_structured`: boolean (default `false`). Allows explicit JSON / `response_format` / `json_object` / `json_schema` requests to remain protected instead of abstaining as `off/structured-output`. Safe because ASCII JSON syntax (`{ } [ ] " : ,`) is always permitted in every profile.

### Legacy `v0.1.2` Compatibility (`ko_output_policy`)

- Request field `"ko_output_policy": "auto" | "on" | "off"` continues to work identically.
- Response headers return **both** `X-Strata-Lang-Policy: strict;profile=ko` and legacy `X-Strata-Ko-Policy: on` (or `off`).

## Script Lattice Routing & `CH_TOOL` (`v0.2.1`–`v0.2.4`)

- **Pure-function full-history scan**: Reads human text spans across all turns while ignoring `tool_result` / `function_call_output` parts and stripping agent/IDE XML harness wrappers (`<system-reminder>`, `<t3_code_instructions>`, etc.).
- **Invariant U**: Never narrows below scripts written by the human user; never infers a Latin-only `en` mask when `tools` or harness wrappers are active.
- **KV-cache safe `auto`**: Leaves `messages[0]` untouched so long prompt prefixes remain cache-eligible across tool loops.
- **Recent-window multilingual & `ko-cjk` fallback**: Checks only the most recent 2 non-Latin human turns; when `ko-cjk.q4lp` is compiled, Hangul + Kana/Han i18n sessions route to `strict;profile=ko-cjk;tier=open` (blocking Arabic/Cyrillic) instead of `off/multilingual`.
- **Phase 2 `CH_TOOL` channel separation**: On tool-enabled requests, `server.py` passes `lang_tool=<open>,<close>` to the C++/CUDA engine so `<tool_call>…</tool_call>` payloads pass all scripts unmasked (while blocking premature EOS and enforcing closure on final budget), and visible text resumes strict masking on the first token after `</tool_call>`.
- **Conversation-wide multimodal `GENI` abstain**: Checks all messages and both OpenAI/Anthropic image shapes plus `strata_img_keys` so multimodal follow-up turns never collide with Strata's vision prefix.

## Verification, Audit & Telemetry Commands

```bash
# 1. Verify OFF baseline
STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081 --disabled

# 2. Enable policy without restarting Strata & smoke test
python3 release.py enable --runtime "$RUNTIME"
STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081

# 3. Full 15-case adversarial + A/B live audit
python3 benchmarks/live_audit.py \
  --host 127.0.0.1 --port 18081 \
  --model qwen3.8-flash-next-iq3_s \
  --state-file "$RUNTIME/policy-state"

# 4. Summarize privacy-safe routing telemetry JSONL
python3 benchmarks/analyze_telemetry.py --telemetry "$RUNTIME/routing-telemetry.jsonl"

# 5. Instant zero-restart rollback (takes effect on next request)
python3 release.py disable --runtime "$RUNTIME"
```

## License and Attribution

- Project license: **[Apache License 2.0](../LICENSE)** (`SPDX-License-Identifier: Apache-2.0`).
- Strata-derived patch anchors retain [Strata MIT License](../licenses/Strata-MIT.txt) ([Niko1221/Strata](https://github.com/Niko1221/Strata)).
- UCD 17.0.0 assets (`assets/ucd17/`) follow [Unicode License v3](https://www.unicode.org/license.txt).
- Shared GPU L2 bitset / Theorem 4 / MTHR architecture: [Burntgogi/qwen4-35B-lang-output](https://github.com/Burntgogi/qwen4-35B-lang-output). See [NOTICE](../NOTICE).
