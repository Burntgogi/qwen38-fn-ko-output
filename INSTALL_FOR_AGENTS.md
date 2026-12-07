# 설치 에이전트 안내 (v0.2.1)

이 문서를 에이전트에게 전달하고, 로컬 환경에서 Qwen 3.8 Flash Next 다국어 출력 정책(`v0.2.1`)의 설치와 검증을 요청하세요. 수동 절차는 [README (한국어)](README.ko.md)([English](README.md))에 있습니다.

## 입력과 시작 조건

- 로컬에 Linux, NVIDIA CUDA 툴킷(`nvcc`), Python 3.12+, `numpy`, Git, CMake, Ninja/Make, Strata `0.1.75+` Git 체크아웃, Qwen 3.8 Flash Next 팩(`tokenizer/vocab.json` + `token_type.json`)이 있는지 확인합니다.
- 기존 실행 작업 디렉터리, 서버 JSON, 포트, 기존 서비스 재실행 명령을 확보합니다. 프로필 내 비밀값·API 키·대화 원문을 외부로 전송하거나 로그에 노출하지 않습니다.
- 비어 있는 새 런타임 디렉터리와 미사용 루프백 포트를 지정합니다. 기존 서비스 중지·전환은 사용자가 요청한 경우에만 수행합니다.

## 실행 순서

1. `release.py prepare --strata "$STRATA" --pack "$PACK" --runtime "$RUNTIME"`를 실행합니다.
   - 특정 Strata 커밋을 하드 고정하지 않고 5개 파일 앵커 검증(`engine/` + `terminal/`)을 수행하며, 15개 언어 `.q4lp` 테이블을 컴파일하고 초기 `policy-state`를 `off`로 둡니다.
   - `native/qwen4_policy.so`가 없으면 Linux에서 `g++`/`clang++`로 자동 빌드됩니다.
2. `-DSTRATA_GEOMETRY=flash_next` (기본값) 및 대상 GPU의 `CMAKE_CUDA_ARCHITECTURES`로 별도 `strata` 바이너리를 빌드합니다.
3. `STRATA_LANG_POLICY_STATE`(또는 기존 `STRATA_KO_POLICY_STATE`), `STRATA_Q4LP_DIR`, `STRATA_Q4LP_MTHR=2.0`, `STRATA_Q4LP_MARGIN=0.5`, `PYTHONPATH="$RUNTIME/source/terminal:..."`를 설정하고 루프백(`--offline`)에서 서버를 시작합니다. 한국어 주사용 에이전트 서버에서는 필요 시 선택 환경변수 `STRATA_DEFAULT_PROFILE=ko-open`과 `STRATA_LANG_TELEMETRY_LOG="$RUNTIME/routing-telemetry.jsonl"`을 추가할 수 있습니다.
4. `smoke.py --port <PORT> --disabled`로 OFF 기준선과 양쪽 응답 헤더(`X-Strata-Lang-Policy: off`, `X-Strata-Ko-Policy: off`)를 확인합니다.
5. `release.py enable --runtime "$RUNTIME"` 후 서버 재기동 없이 `smoke.py --port <PORT>`를 실행해 한국어 split-Hangul, 기존 `ko_output_policy` 하위 호환(`off`/`on`), 인용어 보존(`'東京'`), 러시아어(`ru`) 동작을 확인합니다.
6. 필요 시 `benchmarks/live_audit.py`로 15개 적대적·기능·A/B 전체 감사를 수행합니다.
7. 롤백이 필요하면 `release.py disable --runtime "$RUNTIME"`로 재기동 없이 즉시 해제하거나, 기존 엔진 서비스로 복귀합니다.

## 보고할 결과

사용한 릴리스(`v0.2.1`), Strata 커밋, CUDA 아키텍처 및 빌드 결과, 검증 포트, `smoke.py` / `live_audit.py` 통과 여부, 최종 `policy-state`, 롤백 확인 결과를 보고합니다. 경로·호스트명·API 키·요청 원문은 마스킹합니다.
