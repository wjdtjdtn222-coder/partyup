# PartyUp

리그 오브 레전드, 배틀그라운드, 발로란트에서 함께 게임할 파티원을 모집하는 웹서비스입니다. 게임과 모드별로 모집글을 찾고, 파티장이 신청을 승인하면 참여자끼리 게임 닉네임을 공유하고 채팅할 수 있습니다.

## 사용 방법

1. 회원가입 후 **내 파티 → 내 게임 계정 관리**에서 게임 닉네임을 등록합니다. 리그 오브 레전드와 발로란트는 태그라인도 입력합니다.
2. 파티장은 모집글을 작성하고 다른 회원은 원하는 파티에 신청합니다.
3. 파티장이 승인하면 참여 인원이 늘어납니다. 정원이 차면 자동으로 마감되고, 탈퇴나 강퇴로 빈자리가 생기면 다시 모집합니다.
4. 파티장과 승인된 회원은 파티 상세 화면에서 닉네임을 복사하고 채팅합니다. 파티를 종료하면 초대 정보와 채팅 열람이 중단됩니다.

## 기술 구성

| 구분 | 사용 기술 |
| --- | --- |
| 화면 | Jinja, HTML, CSS, JavaScript Fetch API |
| 서버 | Python 3.14, Flask, Flask-WTF, Werkzeug |
| 데이터베이스 | SQLite, Python sqlite3 |
| 배포 | Ubuntu 24.04, Docker Compose, Gunicorn |
| 테스트 | pytest, Playwright, Microsoft Edge |

## 환경변수

저장소를 복제한 뒤 프로젝트 최상위 폴더에서 실행합니다. Windows와 JCloud 중 사용할 환경의 설치 절차를 따릅니다.

```sh
git clone https://github.com/wjdtjdtn222-coder/partyup.git
cd partyup
```

`.env.example`은 설정 예시입니다. 실제 값은 환경별로 별도의 `.env` 파일에 저장합니다.

| 변수 | 용도 | 기본값 또는 조건 |
| --- | --- | --- |
| SECRET_KEY | 세션 및 CSRF 서명 | 필수, 환경별로 생성한 난수 |
| DEMO_PASSWORD | 예시 계정의 공통 비밀번호 | 예시 데이터 생성 시 필요 |
| BIND_IP | Docker 호스트의 수신 주소 | 로컬 127.0.0.1, JCloud 0.0.0.0 |
| HOST_PORT | Docker 호스트의 웹 포트 | 로컬 8000, JCloud 80 |

## 로컬 설치 및 실행 (Windows PowerShell)

Python 3.14와 Git이 필요합니다. 새로 설치할 때 다음 명령으로 가상환경과 설정 파일을 만듭니다. 기존 `.env`가 있으면 생성 명령은 건너뜁니다.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -c "import secrets; open('.env','x').write('SECRET_KEY='+secrets.token_hex(32)+'\nDEMO_PASSWORD='+secrets.token_urlsafe(18)+'\n')"
```

### DB 초기화와 예시 데이터

`init-db`는 `instance/party.db`에 없는 테이블을 만듭니다. `seed`는 예시 회원, 게임 계정, 모집글과 신청 내역을 추가합니다. 예시 데이터가 필요 없으면 두 번째 명령을 생략합니다. 기존 DB는 마이그레이션이 필요한 경우 같은 폴더에 백업한 뒤 변경합니다.

```powershell
.venv\Scripts\python -m flask --app app init-db
.venv\Scripts\python -m flask --app app seed
.venv\Scripts\python -m flask --app app run --port 5000
```

[로컬 서비스](http://127.0.0.1:5000/)에 접속합니다. 이후에는 마지막 실행 명령만 사용합니다. 기존 버전 DB를 업그레이드할 때는 서버를 중지한 뒤 `.venv\Scripts\python -m flask --app app migrate`를 실행합니다.

예시 계정은 최초 생성 시의 `DEMO_PASSWORD`로 로그인합니다. 이후 환경변수를 바꾸거나 시드를 다시 실행해도 기존 비밀번호는 변경되지 않습니다.

## Docker 로컬 실행

Docker Compose와 프로젝트 루트의 `.env`가 필요합니다. 기본 설정에서 `docker compose up -d --build`로 시작하고 [로컬 서비스](http://127.0.0.1:8000/)에 접속합니다. 예시 데이터는 `docker compose exec web flask --app app seed`로 추가합니다. `docker compose stop`으로 정지하고 `docker compose start`로 다시 실행합니다. Docker 볼륨과 Windows 직접 실행 DB는 서로 분리됩니다.

## JCloud 배포 (Ubuntu 24.04)

배포 예정 주소는 [http://s.jedutools.io:20024](http://s.jedutools.io:20024)입니다. JCloud의 공인 포트 20024가 서버의 80번 포트로 연결되도록 설정합니다. Docker는 서버의 80번 포트를 컨테이너의 Gunicorn 포트 8000으로 전달합니다.

Git, Python 3, Docker와 Compose 플러그인이 설치된 서버에서 저장소를 복제합니다. 프로젝트 루트에서 최초 한 번만 서버용 설정을 생성합니다.

```bash
umask 077
python3 -c "import secrets; open('.env','x').write('SECRET_KEY='+secrets.token_hex(32)+'\nDEMO_PASSWORD='+secrets.token_urlsafe(18)+'\nBIND_IP=0.0.0.0\nHOST_PORT=80\n')"
```

다음 명령으로 실행합니다. 기존 서버에 설정 파일이 있다면 먼저 포트 설정을 확인합니다.

```bash
sudo docker compose config --quiet
sudo docker compose up -d --build
sudo docker compose ps
```

컨테이너가 처음 시작될 때 빈 DB를 초기화하고, 기존 DB가 있으면 마이그레이션을 실행합니다. 새 시연 환경에 예시 데이터를 넣을 때만 다음 명령을 실행합니다.

```bash
sudo docker compose exec web flask --app app seed
```

DB는 `data` 볼륨의 `/srv/instance`에 저장됩니다. 다른 컴퓨터에서 위 주소로 접속해 로그인, 신청, 승인을 확인하고 `sudo docker compose restart web` 이후에도 같은 파티와 승인 내역이 유지되는지 확인합니다. HTTP 환경에서는 별도의 시연용 비밀번호만 사용합니다.

## 테스트

프로젝트 루트에서 Windows 가상환경을 사용합니다. 테스트는 임시 DB에서 실행됩니다.

```powershell
.venv\Scripts\python -m pytest -v --tb=short
```

브라우저 테스트는 Microsoft Edge가 설치된 Windows에서 실행합니다. 화면 캡처는 로컬 `docs` 폴더에 저장됩니다.

```powershell
.venv\Scripts\python -m pip install playwright==1.66.0
.venv\Scripts\python -m tests.browser
```
