from werkzeug.security import generate_password_hash, check_password_hash
from .. import rules
from ..db import connection
from ..repositories import auth


def register(data):
    name, nick, password = rules.account(data)
    hashed = generate_password_hash(password)
    with connection(True) as db:
        rules.check(not auth.find(db, name), "username", "이미 사용 중인 아이디입니다.")
        rules.check(not auth.taken(db, nick), "nickname", "이미 사용 중인 닉네임입니다.")
        auth.create(db, name, nick, hashed)


def login(data):
    with connection() as db:
        user = auth.find(db, data.get("username", "").strip().lower())
    rules.check(user and check_password_hash(user["password_hash"], data.get("password", "")),
                "password", "아이디 또는 비밀번호를 확인해 주세요")
    return user["id"]
