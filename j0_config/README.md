# J0 개인 설정

## 역할 분리

- `step01_import_secret_info.py`: API 키·시크릿을 입력하는 개인 파일입니다. Git과 AI 문맥에서 제외됩니다.
- `step02_fill_account_info.py`: 계좌번호, 브로커, 시장, 통화, 수수료와 step01 키 연결만 적는 개인 파일입니다. 함수나 DB·네트워크·실행 모드는 두지 않습니다.
- `step01_import_secret_info_example.py`, `step02_fill_account_info_example.py`: 설정 파일 템플릿으로 Git에 포함됩니다.
- `infrastructure/`: 계좌 데이터 조회, 실행 시 환경변수 적용, 토큰 캐시 경로 기본값 등 공통 처리를 관리합니다.

## 최초 설정 (Windows PowerShell)

저장소 루트에서 실행합니다. 기존 개인 설정 파일은 덮어쓰지 않습니다.

```powershell
if (-not (Test-Path ".\j0_config\step01_import_secret_info.py")) {
    Copy-Item ".\j0_config\step01_import_secret_info_example.py" ".\j0_config\step01_import_secret_info.py"
}
if (-not (Test-Path ".\j0_config\step02_fill_account_info.py")) {
    Copy-Item ".\j0_config\step02_fill_account_info_example.py" ".\j0_config\step02_fill_account_info.py"
}
```

`step01_import_secret_info.py`에는 키 원문만 입력하고, `step02_fill_account_info.py`에서는 사용할 계좌마다 해당 키 상수를 연결합니다. 키 하나를 여러 계좌에서 공유할 경우에도 각 계좌 설정에서 어느 키를 사용하는지 명시합니다.

국내·해외 KIS는 보통 같은 App Key/App Secret 쌍을 사용할 수 있습니다. `KIS_OVERSEAS_API_KEY`와 `KIS_OVERSEAS_API_SECRET`은 반드시 별도로 발급해야 하는 값이 아닙니다. 비워 두면 계좌 파일에서 국내 키 쌍을 해외 계좌에도 연결합니다. 모의/실전 여부는 계좌 정보가 아니라 실행 설정이며, KIS는 기본 모의 모드로 시작합니다.
- 한국투자증권의 경우 API 하나가 계좌 하나에 대응됩니다. 여러 계좌를 쓰겠다면 API를 여러 개 신청해야 함.
- 빗썸 https://www.bithumb.com/react/api-support/management-api 에서 관리 가능.

## Git 및 동기화 보안

`.gitignore`와 `.aiignore`는 실제 개인 설정 파일을 제외하고 예제 파일만 추적하게 합니다. `git check-ignore -v j0_config/step01_import_secret_info.py j0_config/step02_fill_account_info.py`로 확인할 수 있습니다. 단, Git ignore는 OneDrive/Dropbox 같은 폴더 동기화를 막지 않습니다. 이 저장소가 OneDrive 안에 있으므로 클라우드에도 비밀 파일을 올리면 안 된다면 저장소 위치를 로컬 전용 폴더로 옮기거나 동기화 예외를 설정하세요.

Git ignore는 이미 추적된 파일에 소급 적용되지 않습니다. 실수로 키가 커밋·공유되었다면 즉시 폐기하고 재발급하세요. 백테스트만 실행할 때는 키를 비워두고 실계좌 API를 호출하지 마세요.
