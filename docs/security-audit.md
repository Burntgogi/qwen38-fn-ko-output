# 보안·개인정보 감사 (v0.2.0)

검토일 2026-12-07 · 배포 대상 `v0.2.0`

`v0.2.0`은 설치자가 지정한 Strata `0.1.75+` 체크아웃의 현재 커밋을 내보내 `flash_next` 지오메트리와 5개 파일 앵커 패치를 적용합니다. Git 대체 객체 차단, 아카이브 형식 검사, 런타임 권한 제한, fail-closed 센티넬 및 커밋 배리어를 기본 적용합니다.

## 핵심 보안·격리 설계

| 항목 | 위험 | 처리 |
| --- | --- | --- |
| 로컬 Git 객체 대체 | 로컬 `refs/replace`가 내보내는 Strata 소스를 변조할 수 있음 | `git --no-replace-objects rev-parse`/`archive` 사용 및 일반 파일·디렉터리만 허용하는 Python `tarfile(..., filter="data")` 적용 |
| 패치 불일치 / 엔진 드리프트 | 업스트림 코드 변경 시 잘못된 위치에 패치될 위험 | 5개 파일 모두 유일 일치(`count == 1`) 앵커 검증과 Python `ast.parse()` 검증을 통과하지 못하면 fail-closed 중단 |
| 클라이언트 경로·모델 주입 | 요청 JSON으로 임의 파일 경로나 내부 플래그를 주입할 위험 | `adapter_path`, `lora_path`, `head_mask_path`, `utf8_table_path` 및 `_strata_lang_*` 내부 키 사전 거부/제거 |
| 빈 후보 집합 / NaN 로짓 | 기존 샘플러 폴백이 토큰 `0`을 조용히 방출할 위험 | `q4lp_strict` 모드에서 빈 후보(`-1`)·비유한(`-2`) 센티넬 반환, KV 커밋 직전 `commit_barrier`와 `VisibleStreamGuard` 이중 검증 |
| 런타임 권한 및 정책 스위치 | 공유 호스트에서 상태 파일이나 런타임 메타데이터 노출 위험 | 새 런타임 `0700` 생성, `runtime.json`·`policy-state` 원자적 교체, 기본 `policy-state=off` 시작 |
| 네트워크·외부 연동 | 루프백 바인딩만으로는 원격 이미지·MCP 호출을 막지 못함 | `--offline` 기본 실행 권장, `smoke.py`는 리디렉션·프록시 비활성화 및 `127.0.0.1` 전용 요청 |

## 배포 파일과 개인정보

- 공개 저장소에는 API 키, 사설 IP/호스트명, 개인 경로, 대화 원문, 컴파일 바이너리(`.dll`/`.so`/`.q4lp`)를 포함하지 않습니다.
- `assets/ucd17/` 파일은 공식 [Unicode Character Database 17.0.0](https://www.unicode.org/Public/17.0.0/ucd/)의 SHA-256 고정 검증본([Unicode License v3](https://www.unicode.org/license.txt))입니다.
- `docs/index.html` 정적 웹 안내는 외부 스크립트·트래커·폰트 CDN 없이 동작하며 브라우저 저장소나 네트워크로 입력값을 전송하지 않습니다.
- `STRATA_API_KEY`는 `smoke.py`에서 `127.0.0.1` 검증 요청 헤더에만 사용됩니다.
