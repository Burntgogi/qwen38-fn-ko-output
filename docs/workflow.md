# 작동 흐름도 (v0.2.0)

[README (English)](../README.md) · [README (한국어)](../README.ko.md) · [웹 안내](index.html)

## 1. 요청 처리 및 GPU L2 마스킹 흐름

```mermaid
flowchart LR
    A["HTTP 요청<br/>OpenAI / Responses / Anthropic"] --> B["Service.prepare()<br/>language_policy / ko_output_policy 라우팅<br/>+ 동적 lang_allow 생성"]
    B --> C{"정책 활성?"}
    C -- "아니오 (off / abstain)" --> Z["기존 Strata 원본 경로<br/>0% 변경"]
    C -- "예 (15개 프로파일)" --> D["디코딩 윈도우 (T = 1..5)<br/>--spec &amp; --pipeline-windows 2"]
    D --> E{"Theorem 4 Fast-Path?<br/>Greedy &amp; 전 행 argmax 유효"}
    E -- "예 (Greedy ~99.8%)" --> G["248K 로짓 전개 및<br/>GPU 커널 3개 전체 생략 (~0 us)"]
    E -- "아니오 (샘플링 또는 누출 스파이크)" --> F["GPU L2 비트셋 (&lt;124 KiB)<br/>+ Margin-Aware MTHR<br/>+ 센티넬 가드 (-1/-2)"]
    G --> H["커밋 배리어<br/>(ver.commit / pl_commit_async 직전)"]
    F --> H
    H --> I["VisibleStreamGuard<br/>+ X-Strata-Lang-Policy<br/>+ X-Strata-Ko-Policy"]
```

## 2. 핵심 개선점 (`v0.1.2` → `v0.2.0`)

| 항목 | `v0.1.2` (기존) | `v0.2.0` (현재) |
| --- | --- | --- |
| GPU 마스크 메모리 | FP32 `device_bias` 전체 테이블 (수백 MB VRAM) | UCD 17.0.0 팩터화 비트셋 (`<= 124 KiB`, GPU L2 상주) |
| Greedy 디코딩 | 매 스텝 248K 로짓 전개 + 샘플러 강제 실행 | Theorem 4 Fast-Path (유효 행 ~99.8% 커널 생략) |
| 자연어 구출 | 없음 (한자 차단 시 어색한 영어 대체 가능) | Margin-Aware MTHR (`margin=0.5`, `+2.0`, 정상 영어 기술어 보존) |
| 지원 언어 | 한국어(`ko`) 단일 | **15개 프로파일** (`ko`, `en`, `de`, `fr`, `es`, `pl`, `vi`, `sr-Latn`, `ru`, `uk`, `sr-Cyrl`, `ru-strict-script`, `ja`, `zh-Hans`, `zh-Hant`) |
| 지원 경로 | `pl_finish`·`tools`·`thinking`·인용어 예외 미지원 (`off` 우회) | `--pipeline-windows 2`(`pl_finish`), `tools`, `thinking`, `preserve_literals` 전부 보호 경로 유지 |
| API 하위 호환 | `ko_output_policy` + `X-Strata-Ko-Policy` | `language_policy` + `X-Strata-Lang-Policy` 및 기존 `ko_output_policy` / `X-Strata-Ko-Policy` / `STRATA_KO_POLICY_STATE` 동시 지원 |
| Strata 대상 | `0.1.60` 고정 평면 경로 | `Strata 0.1.75+` (`flash_next` 기본 지오메트리) 앵커 기반 자동 호환 (커밋 하드 고정 없음) |

## 3. 설치·검증·롤백 흐름

```mermaid
flowchart LR
    P["Strata 0.1.75+ 체크아웃 &amp; Qwen 3.8 FN 팩"] --> Q{"release.py prepare<br/>5파일 앵커 패치 &amp; 15개 .q4lp 컴파일"}
    Q -- 실패 --> X["Fail-Closed 중단<br/>원본 체크아웃 무변경"]
    Q -- 성공 --> R["별도 CUDA 엔진 빌드<br/>-DSTRATA_GEOMETRY=flash_next"]
    R --> S["policy-state=off로 시작<br/>smoke.py --disabled"]
    S --> T["release.py enable<br/>재기동 없이 즉시 적용"]
    T --> U["smoke.py &amp; live_audit.py 통과"]
    U --> V["문제 시 release.py disable<br/>다음 요청부터 즉시 해제"]
```
