from flask import abort
from .. import rules
from ..db import connection
from ..repositories import accounts


def mine(uid):
    with connection() as db:
        return accounts.all_for(db, uid)


def require_account(db, uid, game):
    rules.check(accounts.exists(db, uid, game), "account", "먼저 해당 게임 계정을 등록하세요.")


def change(uid, game, action, data):
    if game not in rules.GAMES or action not in ("create", "edit", "delete"):
        abort(404)
    with connection(True) as db:
        registered = accounts.exists(db, uid, game)
        if action == "create" and registered:
            abort(409, "이미 등록한 게임입니다. 수정 버튼을 이용하세요.")
        if action != "create" and not registered:
            abort(404)
        if action == "delete":
            if accounts.in_use(db, uid, game):
                abort(409, "파티를 운영하거나 참여·신청 대기 중에는 계정을 삭제할 수 없어요.")
            accounts.delete(db, uid, game)
        else:
            name, tag = rules.game_account(data, game)
            accounts.save(db, uid, game, name, tag, registered)
