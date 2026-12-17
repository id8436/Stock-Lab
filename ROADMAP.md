- 디렉토리들 이름 정리하고, gitignore 다시 설정.


- 전략. 사고 바로 팔기 등록이 아니라, 일정기간 산 후에 평가수익이 특정값을 넘으면 팔게 하는 건 어떨까.
- e 를 활용한 최적선택전략.
- MDD(투자잔고의 최대 낙폭) 구현하면 좋겠다.
- 이격도 전략
저자는 3,5,10일 선 중 하나만 넘어도 매수하게끔 두는 편이라고 한다.

로직은 다양한 방법으로 구성 가능할텐데..
- 모든 로직을 통과하는 방법
- 1개라도 통과하면 ㄱㄱ
- 주 로직 검증 후 세부로직 들어가기 등으로?

실거래 관련
- 사는 건 되는 듯한데, 파는 건 어떤 로직으로 이루어질지. 보유종목에서 살펴야 할 듯한데.

## 구조 정리 (2026-10-11)

- [x] j0~j2의 기능 로직은 재배치하지 않는다. `secret.py`는 외부 파일 로더로 전환한다.
- [x] README와 운영 문서의 j3/j5 실행 경로를 실제 `example/<workflow>/` 구조에 맞춘다.
- [x] j5의 중복 `rebalancing` 설정·실행 로직을 `portfolio_rebalancing`에 위임하고 구 경로 호환 래퍼를 유지한다.
- [x] 제거된 `j3_0_back_test`에 의존하던 미사용 `step02_back_test.py`를 제거한다.
- [x] 완료된 TradingEngine 복구 안내를 `docs/history/`로 옮겨 현재 상태를 기록한다.
- [x] Git에 stage되어 있던 로컬 KIS 토큰 캐시는 파일을 보존한 채 index에서 제외한다.
- [x] 실제 secret 파일을 workspace 밖 `%LOCALAPPDATA%\coin\secret.py`로 옮기고 `.aiignore`를 추가한다.
- [x] 참조 없는 phase02 README의 고유 내용을 상위 README에 합친 뒤 제거한다.
- [ ] j3/j5의 나머지 실행 예제와 동적 import·경로 의존성을 단계별로 감사한다.
- [ ] 예제 디렉터리에 놓인 수동 smoke 스크립트의 유지·이동 여부를 사용처 확인 후 결정한다.

## J0 설정 구조 업데이트 (2026-10-13)

기존의 `%LOCALAPPDATA%\\coin\\secret.py` 로더 방식은 이후 요청으로 교체했다. 현재 raw API 키는 Git 제외 대상인 `j0_config/secret.py`에 두고, 로컬 `j0_config/account_info.py`에서 계좌별로 해당 상수를 연결한다. `.gitignore`는 OneDrive 등 클라우드 동기화를 막지 않는다.
- [ ] 기존에 workspace 안에 있었던 API/DB 자격 증명을 교체한다.
- [ ] 필요하면 외부 파일 방식에서 OS 자격 증명 저장소/환경 변수로 추가 이관한다.
