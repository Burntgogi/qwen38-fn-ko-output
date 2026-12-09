# Benchmarks, Architecture Delta & Compatibility (`qwen38-fn-ko-output`)

Detailed measured benchmarks, `v0.1.2 → v0.2.4` architecture delta, 16-profile GPU L2 footprints, and Strata version compatibility moved out of the main [README](../README.md).

## `v0.1.2` → `v0.2.4` Evolution

| Capability | `v0.1.2` (Legacy) | `v0.2.4` (Current) |
| --- | --- | --- |
| GPU Mask Footprint | FP32 `device_bias` table (hundreds of MB VRAM) | UCD 17.0.0 factored bitset (`62–93 KiB`, GPU L2-resident) |
| Greedy Decode | Full 248K logit materialization & sampler every step | Theorem 4 Fast-Path (**100%** kernel skip on valid greedy rows) |
| Target-Language Rescue | None (can fall back to awkward English words) | Margin-Aware MTHR (`margin=0.5`, `+2.0`, preserves normal technical English) |
| Languages | Korean (`ko`) only | **16 language profiles** (incl. `ko-cjk` i18n fallback) |
| Supported Paths | Bypassed `pl_finish`, `tools`, `thinking`, quoted literals | Phase 2 **`CH_TOOL`** tool-call pass-through, `--pipeline-windows 2` (`pl_finish`), `tools`, `thinking`, strict `preserve_literals`, plus opt-in `allow_structured` JSON |
| Routing & Multimodal | Per-turn last-message heuristic | Script Lattice (`Invariant U`), `ko-cjk` fallback, KV-cache safe `auto`, typed `VisibleStreamGuard` holdback, conversation-wide multimodal `GENI` abstain (`strata_img_keys` double guard) |
| API / Header Compatibility | `ko_output_policy` / `X-Strata-Ko-Policy` | `language_policy` / `X-Strata-Lang-Policy` + legacy `ko_output_policy` / `X-Strata-Ko-Policy` |
| Strata Versioning | Tied to `0.1.60` flat paths | Dual-anchor `0.1.75.1–0.1.77` (`flash_next` default geometry, MTP + DFlash2, no hardcoded commit lock) |

## Measured Live Results (Dual RTX 3090 · `GSQ-RCO-IQ3_S`)

Measured on Dual RTX 3090 (48 GB VRAM) running **Qwen 3.8 Flash Next `GSQ-RCO-IQ3_S`** (`Strata 0.1.75.1`, `-DSTRATA_GEOMETRY=flash_next`, `--pipeline-windows 2`, `--layer-split 25`, `--spec 4`, MTP) using [smoke.py](../smoke.py) and [benchmarks/live_audit.py](../benchmarks/live_audit.py):

| Metric | `OFF` (Baseline) | `AUTO` (Active) | Telemetry / Notes |
| --- | --- | --- | --- |
| Greedy A/B (`temp=0.0`, 256 tok median) | `84.00 tok/s` | `85.86 tok/s` (**102.21%**) | Theorem 4 Fast-Path **`830 / 830` rows (100.0%)** |
| Sampled A/B (`temp=0.6`, 256 tok median) | `85.56 tok/s` | `85.71 tok/s` (**100.18%**) | `forbid_top1_blocked=2`, `mthr=2` |
| 700-Token Korean Essay (`temp=0.6`) | `82.0 tok/s` | `81.1 tok/s`, **0** Han | `forbid_top1_blocked=3`, `mthr=2` |
| Forced Chinese Prompt (`strict`/`ko`) | — | **0** Han (`PASS`) | `forbid_top1_blocked=12`, `mthr=8` |
| Quoted Foreign Literals (`'累计'`, `'事项'`, `'東京'`) | — | Preserved + **0** unquoted Han | `extra_allow=8`, `fast_greedy=134/134` |
| Thinking (`17 * 23 = 391`) & Tool Calling | `PASS` | `PASS` (**0** Han) | Thinking `fast_greedy=282/288` (`97.9%`), Tool `extra_allow=4` |
| Multilingual (`en`, `ru`) & Legacy `ko_output_policy` | — | `PASS` | `ru` blocked `2` spikes on GPU; dual headers verified |
| Automated Suite (`v0.2.4`) | — | `pytest` **71 passed, 5 skipped** + C++20 `CH_TOOL` `spec=6` **PASS** | Includes UCD 17.0 proof (16 profiles), `CH_TOOL` barrier harness, Strata `0.1.75.1`/`0.1.77` dual-anchor, multimodal `GENI`, `allow_structured`, & Script Lattice tests |

## 16 Profiles & GPU L2 Footprints

All **16 profiles** are exhaustively verified against Qwen 3.8 Flash Next's 248,320-token vocabulary (`pieces_sha256: 06e3e9fe...`) with **`0` mismatches**:

| Category | Profiles | Allowed Scripts | GPU L2 Root Bitset | Cross-Script Guarantee |
| --- | --- | --- | --- | --- |
| Korean | `ko`, `ko-cjk` | `Hang + Latn` (`ko-cjk` adds `Hani+Hira+Kana`) | `62,080 B` / `93,120 B` | **0%** Han/Cyrl/Kana (`ko`); **0%** Arabic/Cyrl (`ko-cjk`) |
| English & Latin | `en`, `de`, `fr`, `es`, `pl`, `vi`, `sr-Latn` | `Latn` | `62,080 B` | **0%** Han, Hangul, Cyrillic, Kana |
| Cyrillic | `ru`, `uk`, `sr-Cyrl`, `ru-strict-script` | `Cyrl + Latn` (`Cyrl` only for strict) | `93,120 B` | **0%** Han, Hangul, Kana |
| Japanese | `ja` | `Hani + Hira + Kana + Latn` | `93,120 B` | **0%** Hangul, Cyrillic |
| Chinese | `zh-Hans`, `zh-Hant` | `Hani (+ Bopo) + Latn` | `62,080 B` | **0%** Hangul, Cyrillic, Kana |

## Strata Compatibility & Honest Scope

- **No hardcoded commit lock**: `release.py prepare` verifies unique source anchors across Strata `0.1.75.1–0.1.77` (`engine/` + `terminal/` monorepo layout, default `-DSTRATA_GEOMETRY=flash_next`, MTP & DFlash2) and fails closed if upstream anchors drift.
- **Verified baseline**: Built and live-tested on Strata `0.1.75.1` (`e654c31512de7dce66cd767c210ffb28d8e26fb9`), with dual-anchor `ver.run()` patching for Strata `0.1.77` (`v0.2.29` / DFlash2) verified in automated tests. For legacy Strata `0.1.60` flat layouts, use [`v0.1.2`](https://github.com/Burntgogi/qwen38-fn-ko-output/releases/tag/v0.1.2).
- **CUDA compiler note**: Ubuntu 24.04's default `nvcc 12.0` can hit a compiler bug in upstream Strata `iq_kernels.cu`; CUDA `12.6+` / `13.x` is recommended.
- **Automatic pass-through (`off/...`)**: Requests using `response_format` / structured output (unless `allow_structured: true` is explicitly set), `logprobs`, image inputs (conversation-wide `GENI` guard), or parallel multi-script requests pass straight through Strata's unmodified path.
- **Same-script boundary**: Script-level masks cannot prevent same-script lexical slips (e.g., an English word inside a Korean answer where `Latn` is allowed, or Simplified/Traditional Han confusion inside `ja`).
