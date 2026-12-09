<p align="center"><a href="README.md">English</a> · <strong>한국어</strong></p>

<h1 align="center">qwen38-fn-ko-output<br>Strata용 Qwen 3.8 Flash Next 제로-오버헤드 다국어 출력 정책 (v0.2.2)</h1>

<p align="center">모델 가중치를 건드리지 않고 Qwen 3.8 Flash Next의 한국어·영어·러시아어·독일어·폴란드어 등 15개 언어에서 이질 스크립트(한자·키릴 등) 누출을 0%로 차단하는 UTF-8 바이트 DFA + GPU L2 비트셋 + Theorem 4 Greedy Fast-Path + Margin-Aware MTHR 애드온.</p>

<p align="center">
  <a href="https://burntgogi.github.io/qwen38-fn-ko-output/"><strong>웹 안내 · MTHR 시뮬레이터 열기</strong></a> ·
  <a href="https://github.com/Burntgogi/qwen38-fn-ko-output/releases/tag/v0.2.2">v0.2.2 릴리스</a>
</p>

<p align="center">
  <a href="#v012--v020-주요-개선점">v0.2.0 개선점</a> ·
  <a href="#작동-원리">작동 원리</a> ·
  <a href="#지원-언어-15개-프로파일">지원 언어 (15)</a> ·
  <a href="#실서버-검증-결과">실측 결과</a> ·
  <a href="#설치-방법">설치 방법</a> ·
  <a href="#검증-및-롤백">검증·롤백</a> ·
  <a href="docs/workflow.md">작동 흐름도</a> ·
  <a href="INSTALL_FOR_AGENTS.md">설치 에이전트 안내</a> ·
  <a href="docs/security-audit.md">보안·개인정보 감사</a>
</p>

> `v0.2.0`은 [Burntgogi/qwen4-35B-lang-output](https://github.com/Burntgogi/qwen4-35B-lang-output)의 GPU L2 상주 비트셋, Theorem 4 Fast-Path, Margin-Aware MTHR, 15개 다국어 프로파일 아키텍처를 **Qwen 3.8 Flash Next** (`STRATA_GEOMETRY=flash_next`, Strata `0.1.75+`)에 전면 이식한 메이저 업그레이드입니다. 기존 `ko_output_policy` 요청 필드와 `X-Strata-Ko-Policy` 헤더, `STRATA_KO_POLICY_STATE` 환경변수 하위 호환도 그대로 유지합니다.

---

## `v0.1.2` → `v0.2.0` 주요 개선점

| 항목 | `v0.1.2` (기존) | `v0.2.0` (현재) |
| --- | --- | --- |
| GPU 마스크 메모리 | FP32 `device_bias` 전체 테이블 (수백 MB VRAM) | UCD 17.0.0 팩터화 비트셋 (`62–93 KiB`, GPU L2 상주) |
| Greedy 속도 | 매 스텝 248K 로짓 전개 + 샘플러 강제 실행 | Theorem 4 Fast-Path (Greedy 유효 행 **100%** 커널 생략) |
| 자연어 복원 | 없음 (한자 차단 시 어색한 영어 대체 가능) | Margin-Aware MTHR (`margin=0.5`, `+2.0`, 정상 영어 기술어 보존) |
| 지원 언어 | 한국어(`ko`) 단일 | **15개 언어 프로파일** 전체 확장 |
| 지원 경로 | `pl_finish`·`tools`·`thinking`·인용어 예외 미지원 (`off` 우회) | `--pipeline-windows 2` (`pl_finish`), `tools`, `thinking`, 인용 보존(`preserve_literals`) 모두 보호 유지 |
| API / 헤더 호환 | `ko_output_policy` / `X-Strata-Ko-Policy` | `language_policy` / `X-Strata-Lang-Policy` + 기존 `ko_output_policy` / `X-Strata-Ko-Policy` 동시 지원 |
| Strata 호환 | `0.1.60` 고정 평면 경로 | `Strata 0.1.75+` (`flash_next` 기본 지오메트리) 앵커 기반 자동 호환 (커밋 하드 고정 없음) |

## 작동 원리

```mermaid
flowchart LR
    A["HTTP 요청<br/>OpenAI / Responses / Anthropic"] --> B["Service.prepare()<br/>언어 라우팅 &amp; lang_allow 생성"]
    B --> C{"정책 활성?"}
    C -- "아니오 (off / abstain)" --> Z["기존 Strata 원본 경로<br/>0% 변경"]
    C -- "예 (15개 프로파일)" --> D["디코딩 윈도우 (T = 1..5)<br/>--spec &amp; --pipeline-windows 2"]
    D --> E{"Theorem 4 Fast-Path?<br/>Greedy &amp; 전 행 argmax 유효"}
    E -- "예 (Greedy ~100%)" --> G["248K 로짓 전개 및<br/>GPU 커널 3개 전체 생략 (~0 us)"]
    E -- "아니오 (샘플링 또는 누출 스파이크)" --> F["GPU L2 비트셋 (62-93 KiB)<br/>+ Margin-Aware MTHR<br/>+ 센티넬 가드 (-1/-2)"]
    G --> H["커밋 배리어<br/>(KV 커밋 직전 검증)"]
    F --> H
    H --> I["VisibleStreamGuard<br/>+ X-Strata-Lang-Policy<br/>+ X-Strata-Ko-Policy"]
```

1. **요청 분류(`v0.2.1` Script Lattice / Invariant U) 및 동적 `lang_allow`** ([serving.py](qwen38_lang_policy/serving.py), [registry.py](qwen38_lang_policy/registry.py)): 모든 사용자 턴을 순수 함수로 스캔하고(`tool_result`/`function_call_output` 제외, 에이전트·IDE XML 래퍼 제거), `tools`나 하네스 래퍼가 활성화된 상태에서는 Latin 전용 `en` 마스크를 자동 추론하지 않습니다. `auto` 모드에서는 KV 프리픽스 캐시 보존을 위해 `messages[0]`을 변형하지 않습니다. `language_policy`와 기존 `ko_output_policy`(`auto`/`on`/`off`)를 모두 지원하며 `<tool_call>`/`</tool_call>`, `<think>`/`</think>`, `preserve_literals`만 동적 `lang_allow`로 허용합니다.
2. **UTF-8 바이트 DFA + L2 비트셋** ([ucd.py](qwen38_lang_policy/ucd.py), [qwen4_policy.hpp](native/qwen4_policy.hpp)): 고정된 Unicode 17.0.0(`UCD-17.0.0`) 기준으로 `62–93 KiB` GPU L2 상주 루트 비트셋(`.q4lp`)을 컴파일합니다. `아홉`처럼 여러 토큰으로 나뉜 한글 연속 바이트를 정확히 추적해 한글만 살리고 한자 선행 바이트를 차단합니다.
3. **Theorem 4 Greedy Optimistic Fast-Path** ([qwen4_strata_bridge.hpp](native/qwen4_strata_bridge.hpp)): 페널티 없는 Greedy 디코딩에서 unmasked argmax(`h_out[0..T-1]`)가 전 행 유효하면 248,320 FP32 로짓 전개와 GPU 커널 3개를 수학적 무손실로 전부 생략합니다.
4. **Margin-Aware MTHR** ([qwen4_gpu_mask.cuh](native/qwen4_gpu_mask.cuh)): 금지 토큰이 유효 1순위를 `margin(0.5)` 이상 앞설 때만 대상 언어 토큰에 `+2.0` 부스트를 걸어 자연스러운 한국어를 살리고 정상 영어 기술어(`HTTP`, `Python`, `API`)는 100% 보존합니다.
5. **Fail-Closed 센티넬·커밋 배리어·스트림 가드**: 빈 후보 집합(`-1`)·비유한 로짓(`-2`) 발생 시 KV 커밋 전에 중단하고 `ver.commit()`/`pl_commit_async()` 직전 커밋 배리어와 `VisibleStreamGuard`로 이중 검증합니다.

상세 흐름도: [docs/workflow.md](docs/workflow.md).

## 지원 언어 (15개 프로파일)

**UCD 17.0.0** 기준 **15개 프로파일**을 기본 컴파일합니다([ucd.py](qwen38_lang_policy/ucd.py)). Qwen 3.8 Flash Next 248,320 토큰(`pieces_sha256: 06e3e9fe...`)에 대해 15개 전 프로파일 전수 동치 검증(`mismatches = 0`)을 통과했습니다.

| 구분 | 프로파일 | 허용 스크립트 | GPU L2 루트 비트셋 | 이질 스크립트 누출 보장 |
| --- | --- | --- | --- | --- |
| 한국어 | `ko` | `Hang + Latn` (+ CJK 구두점) | `62,080 B` | 한자·키릴·가나 **0%** |
| 영어·라틴계 | `en`, `de`, `fr`, `es`, `pl`, `vi`, `sr-Latn` | `Latn` | `62,080 B` | 한자·한글·키릴·가나 **0%** |
| 키릴계 | `ru`, `uk`, `sr-Cyrl`, `ru-strict-script` | `Cyrl + Latn` (`strict`는 `Cyrl` 단독) | `93,120 B` | 한자·한글·가나 **0%** |
| 일본어 | `ja` | `Hani + Hira + Kana + Latn` | `93,120 B` | 한글·키릴 **0%** |
| 중국어 | `zh-Hans`, `zh-Hant` | `Hani (+ Bopo) + Latn` | `62,080 B` | 한글·키릴·가나 **0%** |

### 호환 범위 및 Strata 버전 정책

- **커밋 하드 고정 없음**: `release.py prepare`는 특정 Strata 커밋 SHA를 잠그지 않고 **5개 파일 소스 앵커 검증**(`engine/` + `terminal/` 모노레포 구조, Strata `0.1.75+`)으로 패치합니다. 앵커가 어긋나면 빌드 전에 즉시 fail-closed 중단됩니다.
- **실측 검증 기준선**: Strata `0.1.75.1` (`e654c31512de7dce66cd767c210ffb28d8e26fb9`, `-DSTRATA_GEOMETRY=flash_next` 기본 지오메트리) 실모델 검증 완료, `v0.2.2`에서 Strata `0.1.75.1`~`0.1.77`(`v0.2.29`) 이중 `ver.run()` 앵커·DFlash2 지원·대화 전체 멀티모달 `GENI` abstain(`strata_img_keys` 이중 방어)·명시적 `allow_structured` JSON 보호를 추가했습니다. (구 Strata `0.1.60` 평면 구조는 [`v0.1.2`](https://github.com/Burntgogi/qwen38-fn-ko-output/releases/tag/v0.1.2) 참고.)
- **우회(Pass-through) 경로**: `response_format` 구조화 출력, `logprobs`, 이미지 입력, 다국어 병렬 표 요청은 `auto` 모드에서 자동으로 비적용(`X-Strata-Lang-Policy: off/...`)됩니다.

## 실서버 검증 결과

Dual RTX 3090 (48 GB VRAM) 실서버에서 **Qwen 3.8 Flash Next `GSQ-RCO-IQ3_S`** (`Strata 0.1.75.1`, `-DSTRATA_GEOMETRY=flash_next`, `--pipeline-windows 2`, `--layer-split 25`, `--spec 4`, MTP)로 [smoke.py](smoke.py)와 [benchmarks/live_audit.py](benchmarks/live_audit.py)를 실행한 실측 결과입니다:

| 측정 항목 | `OFF` (원본 경로) | `AUTO` (`v0.2.0` 활성) | 비고 |
| --- | --- | --- | --- |
| Greedy A/B (`temp=0.0`, 256 tok 중앙값) | `84.00 tok/s` | `85.86 tok/s` (**102.21%**) | Theorem 4 Fast-Path **`830 / 830`행 (100.0%)** |
| Sampled A/B (`temp=0.6`, 256 tok 중앙값) | `85.56 tok/s` | `85.71 tok/s` (**100.18%**) | GPU top-1 금지 차단 `2회` + MTHR `2회` |
| 700토큰 장문 한국어 (`temp=0.6`) | `82.0 tok/s` | `81.1 tok/s`, 한자 **0자** | GPU top-1 금지 차단 `3회` + MTHR `2회` |
| 강제 중국어 프롬프트 압박 (`strict`/`ko`) | — | 한자 **0자** (`PASS`) | GPU top-1 금지 차단 **`12회`** + MTHR **`8회`** |
| 인용 외국어 보존 (`'累计'`, `'事项'`, `'東京'`) | — | 인용어 보존 + 미인용 한자 **0자** | `extra_allow=8` / `fast_greedy=134/134` |
| Thinking (`17 * 23 = 391`) & Tool Calling | `PASS` | `PASS` (한자 **0자**) | Thinking `fast_greedy=282/288` (`97.9%`), Tool `extra_allow=4` |
| 다국어 (`en`, `ru`) & 기존 `ko_output_policy` | — | `PASS` | `ru` GPU 금지 차단 `2회`, `X-Strata-Ko-Policy` 호환 확인 |
| 자동 단위·속성·전수 테스트 | — | `pytest` **67/67** + 15프로파일 248K 전수 **0 오차** | UCD 17.0.0 전수 + Strata `0.1.77` 이중 앵커·멀티모달 `GENI`·`allow_structured`·Script Lattice 회귀 포함 |

## 설치 방법

### 사전 요구사항

- Linux + NVIDIA CUDA 툴킷(`nvcc` 12.6+/13.x 권장¹), CMake, Ninja/Make, Git, Python 3.12+, `numpy`
- Strata `0.1.75+` Git 체크아웃 및 정상 작동 중인 Qwen 3.8 Flash Next 팩(`tokenizer/vocab.json`, `token_type.json`)

¹ Ubuntu 24.04 기본 `nvcc 12.0`은 업스트림 Strata `iq_kernels.cu`의 `if constexpr` 람다에서 컴파일러 버그가 발생할 수 있으므로 CUDA 12.6+ 사용을 권장합니다.

### 1. 격리 런타임 준비 및 15개 `.q4lp` 테이블 컴파일

```bash
STRATA=/path/to/Strata
PACK=/path/to/qwen38-fn-pack
RUNTIME="$HOME/.local/share/qwen38-fn-ko-output/v0.2.2"

python3 release.py prepare \
  --strata "$STRATA" \
  --pack "$PACK" \
  --runtime "$RUNTIME"
```

- 기본값으로 15개 프로파일 전체를 컴파일합니다(일부만 원하면 `--profiles ko,en,ru,ja,zh-Hans,zh-Hant` 지정).
- `native/qwen4_policy.so`가 없으면 Linux에서 `g++`/`clang++`로 자동 빌드됩니다.
- 원본 `$STRATA` 체크아웃은 건드리지 않으며, 초기 `policy-state`는 안전하게 `off`로 생성됩니다.

### 2. 패치된 `strata` 빌드 (`flash_next`)

GPU 아키텍처에 맞게 `CMAKE_CUDA_ARCHITECTURES`를 지정합니다(RTX 3090/3070: `86`, RTX 4090: `89`, RTX 5090: `120`):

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

### 3. 환경변수 설정 후 서버 시작

```bash
export STRATA_LANG_POLICY_STATE="$RUNTIME/policy-state"
export STRATA_Q4LP_DIR="$RUNTIME/tables"
export STRATA_Q4LP_MTHR=2.0
export STRATA_Q4LP_MARGIN=0.5
export PYTHONPATH="$RUNTIME/source/terminal:${PYTHONPATH:-}"

# v0.2.1 선택 운영 환경변수 (저장소 기본값은 모두 미설정):
# export STRATA_DEFAULT_PROFILE=ko-open                     # 순수 라틴 툴/래퍼 요청 기본 폴백: Hang+Latn 허용, 한자 차단, MTHR 비활성
# export STRATA_LANG_TELEMETRY_LOG="$RUNTIME/routing-telemetry.jsonl"  # 프라이버시 안전 메타데이터 JSONL (프롬프트 원문 미기록)
# export STRATA_Q4LP_INJECT_DIRECTIVE=1                     # auto 모드에서 messages[0] 지시문 주입 옵트인 (기본 OFF로 KV 캐시 보존)
```

(기존 런처가 `STRATA_KO_POLICY_STATE`만 설정하더라도 폴백으로 인식됩니다. 수집된 텔레메트리는 `python3 benchmarks/analyze_telemetry.py --telemetry "$RUNTIME/routing-telemetry.jsonl"`로 집계할 수 있습니다.)

## 검증 및 롤백

```bash
# 1. OFF 상태 기준선 검증
STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081 --disabled

# 2. 서버 재기동 없이 정책 활성화
python3 release.py enable --runtime "$RUNTIME"
STRATA_API_KEY="$YOUR_KEY" python3 smoke.py --port 18081

# 3. 15개 적대적·기능·A/B 전체 감사
python3 benchmarks/live_audit.py \
  --host 127.0.0.1 --port 18081 \
  --model qwen3.8-flash-next-iq3_s \
  --state-file "$RUNTIME/policy-state"

# 4. 재기동 없는 즉시 해제 (다음 요청부터 적용)
python3 release.py disable --runtime "$RUNTIME"
```

### 요청별 제어 및 하위 호환

- **신규 다국어 API**:
  ```json
  "language_policy": {
    "mode": "auto",
    "target": "ko",
    "preserve": ["東京"]
  }
  ```
- **기존 `v0.1.2` 하위 호환 API**: `"ko_output_policy": "auto" | "on" | "off"` 그대로 동작합니다.
- **응답 헤더**: `X-Strata-Lang-Policy: strict;profile=ko`와 기존 `X-Strata-Ko-Policy: on`을 함께 반환합니다.

## 참고 및 라이선스

- 본 프로젝트는 **[Apache License 2.0](LICENSE)** (`SPDX-License-Identifier: Apache-2.0`)으로 배포합니다.
- 업스트림 엔진 파생 앵커: [Niko1221/Strata](https://github.com/Niko1221/Strata) ([MIT License](licenses/Strata-MIT.txt)).
- UCD 17.0.0 파일(`assets/ucd17/`): [Unicode License v3](https://www.unicode.org/license.txt).
- 공유 L2 비트셋·Theorem 4·MTHR 아키텍처: [Burntgogi/qwen4-35B-lang-output](https://github.com/Burntgogi/qwen4-35B-lang-output). 상세 고지는 [NOTICE](NOTICE) 참고.
