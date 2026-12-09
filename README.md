<p align="center"><strong>English</strong> · <a href="README.ko.md">한국어</a></p>

<h1 align="center">qwen38-fn-ko-output</h1>

<p align="center">Zero-overhead UTF-8 byte-level DFA + GPU L2 bitset (62–93 KiB) + Theorem 4 fast-path + Margin-Aware MTHR + Phase 2 <code>CH_TOOL</code> channel separation for <strong>Qwen 3.8 Flash Next on Strata 0.1.75.1–0.1.77</strong> (<code>flash_next</code>, MTP &amp; DFlash2). Blocks cross-script leaks across 16 profiles with zero weight changes and full <code>ko_output_policy</code> backward compatibility.</p>

<p align="center">
  <a href="https://burntgogi.github.io/qwen38-fn-ko-output/"><img src="docs/assets/guide-preview.png" width="100%" alt="qwen38-fn-ko-output v0.2.4 interactive guide preview"></a>
</p>

<p align="center">
  <a href="https://burntgogi.github.io/qwen38-fn-ko-output/"><strong>Interactive Guide &amp; MTHR Simulator</strong></a> ·
  <a href="https://github.com/Burntgogi/qwen38-fn-ko-output/releases/tag/v0.2.4">v0.2.4 Release</a> ·
  <a href="docs/benchmarks.md">Benchmarks</a> ·
  <a href="docs/configuration.md">API &amp; Config</a> ·
  <a href="docs/workflow.md">Flowcharts</a> ·
  <a href="INSTALL_FOR_AGENTS.md">Agent Install Guide</a>
</p>

---

## Key Highlights (`v0.2.4`)

| Metric | Measured Result |
| --- | --- |
| **Dual RTX 3090 (`GSQ-RCO-IQ3_S`, MTP)** | Greedy **102.21%** (`85.86 / 84.00 tok/s`, Fast-Path `830/830` = `100%`) · Sampled **100.18%** (`85.71 / 85.56 tok/s`) |
| **Phase 2 `CH_TOOL` (`v0.2.4`)** | `<tool_call>…</tool_call>` C++/CUDA pass-through (`tool_ch=1`, EOS-in-TOOL blocked, MTHR suppressed on tool rows) — foreign-script tool edits pass intact while visible replies stay strictly protected |
| **GPU Footprint** | `62–93 KiB` UCD 17.0.0 factored bitset (GPU L2-resident) vs hundreds of MB in `v0.1.2` |
| **Routing &amp; Safety (`v0.2.1`–`v0.2.4`)** | Script Lattice (`Invariant U`), `ko-cjk` i18n fallback, sealed `preserve_literals`, typed `VisibleStreamGuard` holdback, Strata `0.1.75.1–0.1.77` dual-anchor, multimodal `GENI` abstain, opt-in `allow_structured` JSON |
| **Backward Compatibility** | Supports both `language_policy` / `X-Strata-Lang-Policy` and legacy `ko_output_policy` / `X-Strata-Ko-Policy` / `STRATA_KO_POLICY_STATE` |
| **Automated Suite** | `pytest` **71 passed, 5 skipped** + C++20 `spec=6` `CH_TOOL` barrier harness + 248,320-token **0 mismatches** |

## Quick Start

Requires Linux, CUDA (`nvcc` 12.6+/13.x recommended), CMake, Ninja/Make, Git, Python 3.12+, `numpy`, and a Strata `0.1.75.1–0.1.77` checkout + Qwen 3.8 Flash Next pack.

```bash
# 1. Prepare isolated runtime & compile all 15 .q4lp tables (original Strata checkout stays untouched)
RUNTIME="$HOME/.local/share/qwen38-fn-ko-output/v0.2.4"
python3 release.py prepare --strata /path/to/Strata --pack /path/to/qwen38-fn-pack --runtime "$RUNTIME"

# 2. Build patched strata binary (set CUDA arch: 86=RTX30, 89=RTX40, 120=RTX50)
CUDA_VISIBLE_DEVICES="" cmake -S "$RUNTIME/source/engine" -B "$RUNTIME/build-flash_next" \
  -DCMAKE_BUILD_TYPE=Release -DSTRATA_GEOMETRY=flash_next -DSTRATA_ENABLE_CUDA=ON \
  -DSTRATA_BUILD_TESTS=OFF -DCMAKE_CUDA_ARCHITECTURES=86 -DCMAKE_BUILD_RPATH='$ORIGIN'
CUDA_VISIBLE_DEVICES="" cmake --build "$RUNTIME/build-flash_next" --target strata -j "$(nproc)"

# 3. Export env vars in your Strata launcher & verify (zero-restart enable/disable)
export STRATA_LANG_POLICY_STATE="$RUNTIME/policy-state"
export STRATA_Q4LP_DIR="$RUNTIME/tables"
export STRATA_Q4LP_MTHR=2.0 STRATA_Q4LP_MARGIN=0.5
export PYTHONPATH="$RUNTIME/source/terminal:${PYTHONPATH:-}"

STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081 --disabled
python3 release.py enable --runtime "$RUNTIME"
STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081
# Instant rollback (no restart): python3 release.py disable --runtime "$RUNTIME"
```

## Supported Languages (16 Profiles · UCD 17.0)

| Group | Profiles | Allowed Scripts | Blocked Cross-Script Leaks |
| --- | --- | --- | --- |
| Korean | `ko`, `ko-cjk` | `Hang + Latn` (`ko-cjk` adds `Hani+Hira+Kana` for CJK i18n) | **0%** Han/Cyrl/Kana (`ko`), **0%** Arabic/Cyrl (`ko-cjk`) |
| English &amp; Latin | `en`, `de`, `fr`, `es`, `pl`, `vi`, `sr-Latn` | `Latn` | **0%** Han, Hangul, Cyrillic, Kana |
| Cyrillic | `ru`, `uk`, `sr-Cyrl`, `ru-strict-script` | `Cyrl + Latn` (`Cyrl` only for strict) | **0%** Han, Hangul, Kana |
| Japanese | `ja` | `Hani + Hira + Kana + Latn` | **0%** Hangul, Cyrillic |
| Chinese | `zh-Hans`, `zh-Hant` | `Hani (+ Bopo) + Latn` | **0%** Hangul, Cyrillic, Kana |

## Detailed Documentation

- **[Architecture &amp; Flowcharts](docs/workflow.md)** — UTF-8 byte DFA, Theorem 4 fast-path, GPU L2 bitsets, MTHR, and commit barriers
- **[Benchmarks, `v0.1.2 → v0.2.2` Delta &amp; Compatibility](docs/benchmarks.md)** — Dual 3090 measured table, L2 sizes, Strata `0.1.75.1–0.1.77` policy
- **[Configuration, Request API &amp; Telemetry](docs/configuration.md)** — Env vars, `language_policy` (`allow_structured`, `preserve`), legacy `ko_output_policy`, audit commands, license notices
- **[Agent Installation Guide](INSTALL_FOR_AGENTS.md)** — Step-by-step runbook for automated setup
- **[Security &amp; Privacy Audit](docs/security-audit.md)**

---

Licensed under [Apache-2.0](LICENSE) · Sister repo for Qwen4-35B-A3B: [Burntgogi/qwen4-35B-lang-output](https://github.com/Burntgogi/qwen4-35B-lang-output).
