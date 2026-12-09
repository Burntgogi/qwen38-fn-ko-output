<p align="center"><a href="README.md">English</a> · <strong>한국어</strong></p>

<h1 align="center">qwen38-fn-ko-output</h1>

<p align="center"><strong>Strata 0.1.75.1–0.1.77</strong>(<code>flash_next</code>, MTP·DFlash2)에서 모델 가중치를 건드리지 않고 Qwen 3.8 Flash Next의 16개 프로파일 이질 스크립트 누출을 0%로 차단하는 UTF-8 바이트 DFA + GPU L2 비트셋(62–93 KiB) + Theorem 4 Fast-Path + Margin-Aware MTHR + Phase 2 <code>CH_TOOL</code> 채널 분리 애드온. 기존 <code>ko_output_policy</code> 하위 호환 유지.</p>

<p align="center">
  <a href="https://burntgogi.github.io/qwen38-fn-ko-output/"><img src="docs/assets/guide-preview.png" width="100%" alt="qwen38-fn-ko-output v0.2.4 인터랙티브 가이드 미리보기"></a>
</p>

<p align="center">
  <a href="https://burntgogi.github.io/qwen38-fn-ko-output/"><strong>웹 가이드 · MTHR 시뮬레이터</strong></a> ·
  <a href="https://github.com/Burntgogi/qwen38-fn-ko-output/releases/tag/v0.2.4">v0.2.4 릴리스</a> ·
  <a href="docs/benchmarks.md">실측·비교표</a> ·
  <a href="docs/configuration.md">API·환경변수</a> ·
  <a href="docs/workflow.md">작동 흐름도</a> ·
  <a href="INSTALL_FOR_AGENTS.md">설치 에이전트 안내</a>
</p>

---

## 핵심 요약 (`v0.2.4`)

| 항목 | 실측 결과 |
| --- | --- |
| **Dual RTX 3090 (`GSQ-RCO-IQ3_S`, MTP)** | Greedy **102.21%** (`85.86 / 84.00 tok/s`, Fast-Path `830/830` = `100%`) · Sampled **100.18%** (`85.71 / 85.56 tok/s`) |
| **Phase 2 `CH_TOOL` (`v0.2.4`)** | `<tool_call>…</tool_call>` C++/CUDA 패스스루(`tool_ch=1`, TOOL 내부 EOS 차단·MTHR 억제) — 도구 인자 외국어 편집 100% 보존 + 가시 답변 0% 누출 |
| **GPU 메모리 점유** | `62–93 KiB` UCD 17.0.0 팩터화 비트셋 (GPU L2 상주, `v0.1.2` 수백 MB 대비 대폭 절감) |
| **라우팅·안전성 (`v0.2.1`–`v0.2.4`)** | Script Lattice(`Invariant U`), `ko-cjk` 다국어 i18n 폴백, `preserve_literals` 봉쇄, typed `VisibleStreamGuard` 홀드백, Strata `0.1.75.1–0.1.77` 이중 앵커, 멀티모달 `GENI` 우회, `allow_structured` JSON 보호 |
| **하위 호환성** | `language_policy` / `X-Strata-Lang-Policy`와 기존 `ko_output_policy` / `X-Strata-Ko-Policy` / `STRATA_KO_POLICY_STATE` 동시 지원 |
| **자동 테스트** | `pytest` **71 통과, 5 스킵** + C++20 `spec=6` `CH_TOOL` 배리어 하네스 + 248,320토큰 전수 **0 오차** |

## 빠른 시작

Linux, CUDA(`nvcc` 12.6+/13.x 권장), CMake, Ninja/Make, Git, Python 3.12+, `numpy` 및 Strata `0.1.75.1–0.1.77` 체크아웃·Qwen 3.8 Flash Next 팩이 필요합니다.

```bash
# 1. 격리 런타임 준비 및 15개 .q4lp 테이블 컴파일 (원본 Strata 체크아웃 무변경)
RUNTIME="$HOME/.local/share/qwen38-fn-ko-output/v0.2.4"
python3 release.py prepare --strata /path/to/Strata --pack /path/to/qwen38-fn-pack --runtime "$RUNTIME"

# 2. 패치된 strata 빌드 (GPU 아키텍처: 86=RTX30, 89=RTX40, 120=RTX50)
CUDA_VISIBLE_DEVICES="" cmake -S "$RUNTIME/source/engine" -B "$RUNTIME/build-flash_next" \
  -DCMAKE_BUILD_TYPE=Release -DSTRATA_GEOMETRY=flash_next -DSTRATA_ENABLE_CUDA=ON \
  -DSTRATA_BUILD_TESTS=OFF -DCMAKE_CUDA_ARCHITECTURES=86 -DCMAKE_BUILD_RPATH='$ORIGIN'
CUDA_VISIBLE_DEVICES="" cmake --build "$RUNTIME/build-flash_next" --target strata -j "$(nproc)"

# 3. 런처 환경변수 설정 후 검증 (서버 재기동 없이 즉시 활성화·해제)
export STRATA_LANG_POLICY_STATE="$RUNTIME/policy-state"
export STRATA_Q4LP_DIR="$RUNTIME/tables"
export STRATA_Q4LP_MTHR=2.0 STRATA_Q4LP_MARGIN=0.5
export PYTHONPATH="$RUNTIME/source/terminal:${PYTHONPATH:-}"

STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081 --disabled
python3 release.py enable --runtime "$RUNTIME"
STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081
# 즉시 롤백 (재기동 불필요): python3 release.py disable --runtime "$RUNTIME"
```

## 지원 언어 (16개 프로파일 · UCD 17.0)

| 구분 | 프로파일 | 허용 스크립트 | 차단 보장 |
| --- | --- | --- | --- |
| 한국어 | `ko`, `ko-cjk` | `Hang + Latn` (`ko-cjk`는 CJK i18n용 `Hani+Hira+Kana` 추가) | 한자·키릴·가나 **0%** (`ko`), 아랍어·키릴 **0%** (`ko-cjk`) |
| 영어·라틴계 | `en`, `de`, `fr`, `es`, `pl`, `vi`, `sr-Latn` | `Latn` | 한자·한글·키릴·가나 **0%** |
| 키릴계 | `ru`, `uk`, `sr-Cyrl`, `ru-strict-script` | `Cyrl + Latn` (`strict`는 `Cyrl` 단독) | 한자·한글·가나 **0%** |
| 일본어 | `ja` | `Hani + Hira + Kana + Latn` | 한글·키릴 **0%** |
| 중국어 | `zh-Hans`, `zh-Hant` | `Hani (+ Bopo) + Latn` | 한글·키릴·가나 **0%** |

## 상세 문서

- **[작동 구조 및 흐름도](docs/workflow.md)** — UTF-8 바이트 DFA, Theorem 4 Fast-Path, GPU L2 비트셋, MTHR, 커밋 배리어
- **[실측 벤치마크·`v0.1.2 → v0.2.2` 비교·호환성](docs/benchmarks.md)** — Dual 3090 실측표, L2 크기, Strata `0.1.75.1–0.1.77` 정책
- **[환경변수·요청 API·텔레메트리·라이선스](docs/configuration.md)** — `language_policy`(`allow_structured`, `preserve`), `ko_output_policy` 하위 호환, 감사·집계 명령
- **[설치 에이전트 안내](INSTALL_FOR_AGENTS.md)** — 자동화 설치 런북
- **[보안·개인정보 감사](docs/security-audit.md)**

---

[Apache-2.0](LICENSE) 라이선스 · Qwen4-35B-A3B 자매 저장소: [Burntgogi/qwen4-35B-lang-output](https://github.com/Burntgogi/qwen4-35B-lang-output).
