# PartyUp

**[PartyUp 서비스 접속](http://s.jedutools.io:20024)** · [GitHub 저장소](https://github.com/wjdtjdtn222-coder/partyup)

리그 오브 레전드, 배틀그라운드, 발로란트에서 함께 게임할 파티원을 모집하는 웹서비스입니다. 게임과 모드별로 모집글을 찾고, 파티장이 신청을 승인하면 참여자끼리 게임 닉네임을 공유하고 채팅할 수 있습니다.

## 사용 방법

1. 회원가입 후 **내 파티 → 내 게임 계정 관리**에서 게임 닉네임을 등록합니다. 리그 오브 레전드와 발로란트는 태그라인도 입력합니다.
2. 파티장은 모집글을 작성하고 다른 회원은 원하는 파티에 신청합니다.
3. 파티장이 승인하면 참여 인원이 늘어납니다. 정원이 차면 자동으로 마감되고, 탈퇴나 강퇴로 빈자리가 생기면 다시 모집합니다.
4. 파티장과 승인된 회원은 파티 상세 화면에서 닉네임을 복사하고 채팅합니다. 파티를 종료하면 초대 정보와 채팅 열람이 중단됩니다.

## 시연용 계정

아래 역할은 `app/seed.py`의 초기 예시 데이터 기준입니다. 실제 역할은 파티와 신청 상태에 따라 달라집니다. 시연 계정은 공통 비밀번호를 사용하며, 실제 비밀번호는 LMS 제출란을 통해 별도로 제공합니다.

| 아이디 | 닉네임 | 기본 역할 |
| --- | --- | --- |
| leader | 달토끼 | 파티장 |
| guest | 새싹 | 신규 신청자 |
| other | 바다 | 대기 신청자 |
| cloud | 구름 | 다른 파티장 |
| star | 별빛 | 승인된 파티원 |
| moon | 초승달 | 승인된 파티원 |
| tree | 나무 | 승인된 파티원 |

### 기능 확인 순서

1. 일반 브라우저에서 `leader`로 로그인합니다.
2. 시크릿 창에서 `guest`로 로그인합니다.
3. `leader`가 파티장 포함 정원 2명인 파티를 만듭니다.
4. `guest`가 해당 모집글을 찾아 참여를 신청합니다.
5. `leader`가 상세 화면을 새로고침하고 신청 목록에서 새싹을 승인합니다.
6. 인원이 2/2명으로 바뀌고 모집이 자동으로 마감되는지 확인합니다.
7. `guest`가 상세 화면을 새로고침합니다. 두 창에서 게임 닉네임을 복사하고 채팅을 주고받습니다. 자동 복사가 제한되면 선택된 닉네임을 직접 복사합니다.
8. `guest`가 탈퇴한 뒤 `leader`가 새로고침해 1/2명으로 다시 모집하는지 확인합니다.
9. `leader`가 파티를 종료합니다.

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

JCloud 서버에 GitHub 저장소를 복제하고 서버 전용 환경변수를 설정한 뒤 Docker Compose로 배포했습니다. 시연 데이터를 생성하고 계정 비밀번호를 변경했습니다. [외부 접속 주소](http://s.jedutools.io:20024)에서 서비스 화면이 표시되는 것을 확인했습니다.

| 항목 | 배포 구성 |
| --- | --- |
| 서버 | Ubuntu 24.04, vCPU 2개, RAM 2GB, SSD 10GB |
| 도구 | Git 2.43.0, Docker 29.1.3, Docker Compose 2.40.3 |
| 애플리케이션 | Gunicorn 27.0.1에서 Flask 실행 |
| 컨테이너 | `partyup-web-1`, 재시작 정책 `unless-stopped` |
| 포트 연결 | JCloud 공인 20024 → 서버 80 → 컨테이너 8000 |
| 데이터 저장 | SQLite, Docker `data` 볼륨의 `/srv/instance` |

### 새 서버에 배포하는 방법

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

컨테이너를 다시 시작할 때는 `sudo docker compose restart web`을 사용합니다. SQLite 파일이 담긴 볼륨을 삭제하면 데이터가 사라집니다. HTTP 환경에서는 별도의 시연용 비밀번호만 사용합니다.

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
