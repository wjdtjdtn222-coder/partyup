import os
import click
from werkzeug.security import generate_password_hash
from . import rules
from .db import connection
from .repositories import auth, parties

DEMO = dict(zip("leader guest other cloud star moon tree".split(),
                "달토끼 새싹 바다 구름 별빛 초승달 나무".split()))


def demo_accounts(db):
    for name, nick in DEMO.items():
        user = auth.find(db, name)
        if user and user["nickname"] == nick:
            for game in rules.GAMES:
                tag = None if game == "pubg" else "KR1"
                db.execute("""INSERT INTO game_accounts(user_id,game,game_nickname,tagline)
                    VALUES(?,?,?,?) ON CONFLICT(user_id,game) DO NOTHING""",
                    (user["id"], game, "Party" + name.title(), tag))


def seed():
    password = os.getenv("DEMO_PASSWORD", "")
    # 시연 계정에만 짧은 비밀번호를 허용한다. 일반 가입 조건은 rules.py에서 검사한다.
    if not 4 <= len(password) <= 128:
        raise click.ClickException("DEMO_PASSWORD를 4~128자로 설정하세요.")
    with connection(True) as db:
        if not db.execute("INSERT OR IGNORE INTO seeds VALUES('demo')").rowcount:
            return
        users = {}
        for name, nick in DEMO.items():
            if auth.find(db, name) or auth.taken(db, nick):
                raise click.ClickException("예시 계정과 겹치는 회원이 있어 중단했습니다.")
            users[name] = auth.create(db, name, nick, generate_password_hash(password))

        demo_accounts(db)

        def add(name, game, mode, title, count, mic="선택", **options):
            data = dict(game=game, mode=mode, title=title, capacity=rules.GAMES[game]["modes"][mode][1],
                        description="편하게 소통하면서 같이 즐겨요!", mic=mic, **options)
            pid = parties.create(db, users[name], rules.party(data))
            for key in ["star", "moon", "tree"][:count-1]:
                parties.apply(db, pid, users[key])
                aid = parties.roster(db, pid)[-1]["id"]
                parties.transition(db, pid, aid, "PENDING", "APPROVED")
            return pid

        add("cloud", "valorant", "rank", "경쟁전 같이 하실 분", 1, position="감시자")
        add("leader", "pubg", "duo", "듀오로 치킨 도전해요", 1, pubg_match="일반전", perspective="3인칭")
        add("cloud", "lol", "aug_aram", "증바람 즐겜하실 분", 3)
        pid = add("leader", "lol", "aug_aram", "증바람 한 자리 남아요", 4, "필수")
        parties.apply(db, pid, users["other"])
