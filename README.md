<p align="center"><strong>English</strong> · <a href="README.ko.md">한국어</a></p>

<h1 align="center">qwen38-fn-ko-output<br>Zero-Overhead Multilingual Output Policy for Qwen 3.8 Flash Next on Strata (v0.2.2)</h1>

<p align="center">A checkpoint-agnostic UTF-8 byte-level DFA, GPU L2-resident bitset mask, Theorem 4 greedy fast-path, and Margin-Aware MTHR add-on for Qwen 3.8 Flash Next on Strata 0.1.75+. Blocks cross-script leaks across 15 languages with 0% weight modification and full backward compatibility with legacy <code>ko_output_policy</code> clients.</p>

<p align="center">
  <a href="https://burntgogi.github.io/qwen38-fn-ko-output/"><strong>Open Web Guide &amp; MTHR Simulator</strong></a> ·
  <a href="https://github.com/Burntgogi/qwen38-fn-ko-output/releases/tag/v0.2.2">v0.2.2 Release</a>
</p>

<p align="center">
  <a href="#whats-new-in-v020">What's New (v0.2.0)</a> ·
  <a href="#how-it-works">How It Works</a> ·
  <a href="#supported-languages-15-profiles">Languages (15)</a> ·
  <a href="#measured-live-results">Benchmarks</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#verification-and-rollback">Verification &amp; Rollback</a> ·
  <a href="docs/workflow.md">Flowcharts</a> ·
  <a href="docs/security-audit.md">Security Audit</a>
</p>

> `v0.2.0` ports the GPU L2-resident bitset, Theorem 4 greedy fast-path, Margin-Aware MTHR, and 15-language UCD 17.0.0 architecture from [Burntgogi/qwen4-35B-lang-output](https://github.com/Burntgogi/qwen4-35B-lang-output) to **Qwen 3.8 Flash Next** (`STRATA_GEOMETRY=flash_next`, Strata `0.1.75+`), while keeping full backward compatibility with `ko_output_policy`, `X-Strata-Ko-Policy`, and `STRATA_KO_POLICY_STATE`.

---

## What's New in `v0.2.0`

| Capability | `v0.1.2` (Legacy) | `v0.2.0` (Current) |
| --- | --- | --- |
| GPU Mask Footprint | FP32 `device_bias` table (hundreds of MB VRAM) | UCD 17.0.0 factored bitset (`62–93 KiB`, GPU L2-resident) |
| Greedy Decode | Full 248K logit materialization & sampler every step | Theorem 4 Fast-Path (**100%** kernel skip on valid greedy rows) |
| Target-Language Rescue | None (can fall back to awkward English words) | Margin-Aware MTHR (`margin=0.5`, `+2.0`, preserves normal technical English) |
| Languages | Korean (`ko`) only | **15 language profiles** |
| Supported Paths | Bypassed `pl_finish`, `tools`, `thinking`, quoted literals | Full protection on `--pipeline-windows 2` (`pl_finish`), `tools`, `thinking`, `preserve_literals` |
| API / Header Compatibility | `ko_output_policy` / `X-Strata-Ko-Policy` | `language_policy` / `X-Strata-Lang-Policy` + legacy `ko_output_policy` / `X-Strata-Ko-Policy` |
| Strata Versioning | Tied to `0.1.60` flat paths | Anchor-based for `Strata 0.1.75+` (`flash_next` default geometry, no hardcoded commit lock) |

## How It Works

```mermaid
flowchart LR
    A["HTTP Request<br/>OpenAI / Responses / Anthropic"] --> B["Service.prepare()<br/>Route profile &amp; build lang_allow"]
    B --> C{"Policy Active?"}
    C -- "No (off / abstain)" --> Z["Original Strata Path<br/>0% change"]
    C -- "Yes (15 profiles)" --> D["Decode Window (T = 1..5)<br/>--spec &amp; --pipeline-windows 2"]
    D --> E{"Theorem 4 Fast-Path?<br/>Greedy &amp; all T argmax valid"}
    E -- "Yes (Greedy ~100%)" --> G["Skip 248K logits &amp;<br/>all 3 GPU kernels (~0 us)"]
    E -- "No (sampled or leak spike)" --> F["GPU L2 Bitset (62-93 KiB)<br/>+ Margin-Aware MTHR<br/>+ Sentinel Guard (-1/-2)"]
    G --> H["Commit Barrier<br/>(before KV commit)"]
    F --> H
    H --> I["VisibleStreamGuard<br/>+ X-Strata-Lang-Policy<br/>+ X-Strata-Ko-Policy"]
```

1. **Request Admission (`v0.2.1` Script Lattice / Invariant U) & Dynamic `lang_allow`** ([serving.py](qwen38_lang_policy/serving.py), [registry.py](qwen38_lang_policy/registry.py)): Scans all human turns as a pure function (skipping `tool_result`/`function_call_output` parts and stripping agent/IDE XML harness wrappers), never infers a Latin-only `en` mask when `tools` or harness wrappers are active, and preserves KV prefix caches by leaving `messages[0]` untouched in `auto` mode. Supports both `language_policy` and legacy `ko_output_policy` (`auto`/`on`/`off`), and dynamically resolves `<tool_call>`/`</tool_call>`, `<think>`/`</think>`, and quoted foreign literals (`preserve_literals`) into `lang_allow`.
2. **UTF-8 Byte-Level DFA + L2 Bitsets** ([ucd.py](qwen38_lang_policy/ucd.py), [qwen4_policy.hpp](native/qwen4_policy.hpp)): Compiles pinned Unicode 17.0.0 (`UCD-17.0.0`) tables (`62–93 KiB` GPU L2 root bitsets). Handles shared UTF-8 continuation bytes across multi-token Hangul vs Han characters accurately.
3. **Theorem 4 Greedy Optimistic Fast-Path** ([qwen4_strata_bridge.hpp](native/qwen4_strata_bridge.hpp)): When unmasked greedy argmax tokens `h_out[0..T-1]` are already valid across all window rows (no penalties), skips 248K FP32 logit materialization and all 3 GPU kernels with mathematical exactness.
4. **Margin-Aware MTHR** ([qwen4_gpu_mask.cuh](native/qwen4_gpu_mask.cuh)): Boosts target-language tokens (`+2.0` on `ko`) only when a forbidden script token decisively beats the best valid token (`max_forbid > max_valid + margin`, default `0.5`).
5. **Fail-Closed Guards**: Emits `-1` (empty support) / `-2` (non-finite logits) sentinels before KV commit, validates accepted tokens in a pre-commit barrier, and enforces streaming invariants via `VisibleStreamGuard`.

## Supported Languages (15 Profiles)

All **15 profiles** are exhaustively verified against Qwen 3.8 Flash Next's 248,320-token vocabulary (`pieces_sha256: 06e3e9fe...`) with **`0` mismatches**:

| Category | Profiles | Allowed Scripts | GPU L2 Root Bitset | Cross-Script Guarantee |
| --- | --- | --- | --- | --- |
| Korean | `ko` | `Hang + Latn` (+ CJK punct) | `62,080 B` | **0%** Han, Cyrillic, Kana |
| English & Latin | `en`, `de`, `fr`, `es`, `pl`, `vi`, `sr-Latn` | `Latn` | `62,080 B` | **0%** Han, Hangul, Cyrillic, Kana |
| Cyrillic | `ru`, `uk`, `sr-Cyrl`, `ru-strict-script` | `Cyrl + Latn` (`Cyrl` only for strict) | `93,120 B` | **0%** Han, Hangul, Kana |
| Japanese | `ja` | `Hani + Hira + Kana + Latn` | `93,120 B` | **0%** Hangul, Cyrillic |
| Chinese | `zh-Hans`, `zh-Hant` | `Hani (+ Bopo) + Latn` | `62,080 B` | **0%** Hangul, Cyrillic, Kana |

### Strata Compatibility Policy

- **No hardcoded commit lock**: `release.py prepare` verifies 5 unique source anchors across Strata `0.1.75+` (`engine/` + `terminal/` monorepo layout) and fails closed if upstream anchors drift.
- **Verified baseline**: Built and live-tested on Strata `0.1.75.1` (`e654c31512de7dce66cd767c210ffb28d8e26fb9`, default `-DSTRATA_GEOMETRY=flash_next`); dual-anchor `ver.run()` patching (`0.1.75.1`–`0.1.77` / `v0.2.29`), DFlash2 support, conversation-wide multimodal `GENI` abstain (`strata_img_keys` double guard), and opt-in `allow_structured` JSON protection verified in `v0.2.2`. For legacy Strata `0.1.60` flat layouts, use [`v0.1.2`](https://github.com/Burntgogi/qwen38-fn-ko-output/releases/tag/v0.1.2).

## Measured Live Results

Measured on Dual RTX 3090 (48 GB VRAM) running **Qwen 3.8 Flash Next `GSQ-RCO-IQ3_S`** (`Strata 0.1.75.1`, `flash_next`, `--pipeline-windows 2`, `--layer-split 25`, `--spec 4`, MTP) using [smoke.py](smoke.py) and [benchmarks/live_audit.py](benchmarks/live_audit.py):

| Metric | `OFF` (Baseline) | `AUTO` (`v0.2.0` Active) | Telemetry / Notes |
| --- | --- | --- | --- |
| Greedy A/B (`temp=0.0`, 256 tok median) | `84.00 tok/s` | `85.86 tok/s` (**102.21%**) | Theorem 4 Fast-Path **`830 / 830` rows (100.0%)** |
| Sampled A/B (`temp=0.6`, 256 tok median) | `85.56 tok/s` | `85.71 tok/s` (**100.18%**) | `forbid_top1_blocked=2`, `mthr=2` |
| 700-Token Korean Essay (`temp=0.6`) | `82.0 tok/s` | `81.1 tok/s`, **0** Han | `forbid_top1_blocked=3`, `mthr=2` |
| Forced Chinese Prompt (`strict`/`ko`) | — | **0** Han (`PASS`) | `forbid_top1_blocked=12`, `mthr=8` |
| Quoted Foreign Literals (`'累计'`, `'事项'`, `'東京'`) | — | Preserved + **0** unquoted Han | `extra_allow=8`, `fast_greedy=134/134` |
| Thinking (`17 * 23 = 391`) & Tool Calling | `PASS` | `PASS` (**0** Han) | Thinking `fast_greedy=282/288` (`97.9%`), Tool `extra_allow=4` |
| Multilingual (`en`, `ru`) & Legacy `ko_output_policy` | — | `PASS` | `ru` blocked `2` spikes on GPU; dual headers verified |
| Automated Suite | — | `67/67` pytest + 15-profile 248K **0 mismatches** | Includes UCD 17.0 proof, Strata `0.1.75.1`/`0.1.77` dual-anchor, multimodal `GENI`, `allow_structured`, &amp; Script Lattice tests |

## Installation

### Requirements

- Linux + NVIDIA CUDA toolkit (`nvcc` 12.6+/13.x recommended¹), CMake, Ninja/Make, Git, Python 3.12+, `numpy`
- Strata `0.1.75+` Git checkout and working Qwen 3.8 Flash Next pack (`tokenizer/vocab.json`, `token_type.json`)

¹ Ubuntu 24.04's default `nvcc 12.0` can hit a compiler bug in upstream Strata `iq_kernels.cu`; CUDA 12.6+ is recommended.

### 1. Prepare Isolated Runtime & Compile All 15 `.q4lp` Tables

```bash
STRATA=/path/to/Strata
PACK=/path/to/qwen38-fn-pack
RUNTIME="$HOME/.local/share/qwen38-fn-ko-output/v0.2.2"

python3 release.py prepare \
  --strata "$STRATA" \
  --pack "$PACK" \
  --runtime "$RUNTIME"
```

### 2. Build Patched `strata` (`flash_next`)

```bash
CUDA_VISIBLE_DEVICES="" cmake -S "$RUNTIME/source/engine" -B "$RUNTIME/build-flash_next" \
  -DCMAKE_BUILD_TYPE=Release \
  -DSTRATA_GEOMETRY=flash_next \
  -DSTRATA_ENABLE_CUDA=ON \
  -DSTRATA_BUILD_TESTS=OFF \
  -DCMAKE_CUDA_ARCHITECTURES=86 \
  -DCMAKE_BUILD_RPATH='$ORIGIN'

CUDA_VISIBLE_DEVICES="" cmake --build "$RUNTIME/build-flash_next" --target strata -j "$(nproc)"
```

### 3. Configure Environment & Start Server

```bash
export STRATA_LANG_POLICY_STATE="$RUNTIME/policy-state"
export STRATA_Q4LP_DIR="$RUNTIME/tables"
export STRATA_Q4LP_MTHR=2.0
export STRATA_Q4LP_MARGIN=0.5
export PYTHONPATH="$RUNTIME/source/terminal:${PYTHONPATH:-}"

# Optional v0.2.1 operator knobs (all unset by default in the repository):
# export STRATA_DEFAULT_PROFILE=ko-open                     # Pure-Latin tool/wrapper fallback: allows Hang+Latn, blocks Han, disables MTHR
# export STRATA_LANG_TELEMETRY_LOG="$RUNTIME/routing-telemetry.jsonl"  # Privacy-safe metadata JSONL (zero prompt text)
# export STRATA_Q4LP_INJECT_DIRECTIVE=1                     # Opt-in legacy messages[0] directive injection in auto mode (off by default to preserve KV cache)
```

(`STRATA_KO_POLICY_STATE` is also accepted as a fallback if `STRATA_LANG_POLICY_STATE` is unset. Summarize collected telemetry with `python3 benchmarks/analyze_telemetry.py --telemetry "$RUNTIME/routing-telemetry.jsonl"`.)

## Verification and Rollback

```bash
# 1. Verify OFF baseline
STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081 --disabled

# 2. Enable policy WITHOUT restarting Strata
python3 release.py enable --runtime "$RUNTIME"
STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081

# 3. Run full 15-case adversarial + A/B audit
python3 benchmarks/live_audit.py \
  --host 127.0.0.1 --port 18081 \
  --model qwen3.8-flash-next-iq3_s \
  --state-file "$RUNTIME/policy-state"

# 4. Instant zero-restart rollback
python3 release.py disable --runtime "$RUNTIME"
```

## License and Attribution

- Licensed under **[Apache License 2.0](LICENSE)** (`SPDX-License-Identifier: Apache-2.0`).
- Strata-derived patch anchors retain [Strata MIT License](licenses/Strata-MIT.txt) ([Niko1221/Strata](https://github.com/Niko1221/Strata)).
- UCD 17.0.0 assets (`assets/ucd17/`) follow [Unicode License v3](https://www.unicode.org/license.txt).
- Shared GPU L2 bitset / Theorem 4 / MTHR architecture: [Burntgogi/qwen4-35B-lang-output](https://github.com/Burntgogi/qwen4-35B-lang-output). See [NOTICE](NOTICE).
