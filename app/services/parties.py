from flask import abort
from .. import rules
from ..db import connection
from ..repositories import parties as repo
from ..repositories import accounts, chat, auth
from .accounts import require_account
from .chat import allowed

# 동작별로 허용하는 이전 상태와 처리 결과를 한 쌍으로 둔다.
STEPS = {"approve": ("PENDING", "APPROVED"), "reject": ("PENDING", "REJECTED"),
         "cancel": ("PENDING", "CANCELED"), "leave": ("APPROVED", "LEFT"),
         "kick": ("APPROVED", "KICKED")}


def browse(args):
    conditions = rules.filters(args)
    with connection() as db:
        return repo.browse(db, **conditions), conditions


def mine(uid):
    with connection() as db:
        led, history = repo.mine(db, uid)
    active = [p for p in history if p["progress"] == "APPROVED" and p["status"] != "CLOSED"]
    return {"내가 만든 파티": led, "참여 중": active, "신청 내역": history}


def load(db, pid):
    return repo.get(db, pid) or abort(404)


def own(rows, uid):
    return next((a for a in rows if a["user_id"] == uid), None)


def detail(pid, uid, editing=False):
    with connection() as db:
        p = load(db, pid)
        rows = repo.roster(db, pid)
        private = allowed(db, p, uid)
        members = accounts.members(db, pid) if private else []
        registered = bool(uid and accounts.exists(db, uid, p["game"]))
    leader = p["leader_id"] == uid
    me = own(rows, uid)
    if editing:
        require_leader(p, uid)
        require_active(p)
    if p["status"] == "CLOSED" and not (leader or me):
        abort(403)
    names = [p["leader"]] + [a["nickname"] for a in rows if a["status"] == "APPROVED"]
    return dict(p=p, leader=leader, me=me, names=names, rows=rows if leader else [],
                members=members, private=private, registered=registered)


def require_leader(p, uid):
    if p["leader_id"] != uid:
        abort(403, "파티장만 할 수 있어요.")


def require_active(p):
    if p["status"] == "CLOSED":
        abort(409, "이미 종료된 파티예요.")


def require_space(db, p):
    if p["status"] != "OPEN" or repo.members(db, p["id"]) >= p["capacity"]:
        abort(409, "마지막 자리가 이미 찼어요. 목록을 새로 확인해 주세요.")


def recalculate(db, pid):
    p = load(db, pid)
    require_active(p)
    count = repo.members(db, pid)
    rules.check(count <= p["capacity"], "capacity", f"현재 인원 {count}명 이상이어야 해요.")
    status = "FULL" if count == p["capacity"] else "OPEN"
    repo.status(db, pid, status)
    # 인원이 바뀌어도 같은 모집 상태라면 안내를 반복하지 않는다.
    if status != p["status"]:
        chat.system(db, pid, "현재 파티 인원이 모두 모였습니다." if status == "FULL"
                    else "파티원 모집을 다시 시작합니다.")


def create(uid, data):
    with connection(True) as db:
        values = rules.party(data)
        require_account(db, uid, values["game"])
        pid = repo.create(db, uid, values)
        chat.system(db, pid, auth.current(db, uid)["nickname"] + "님이 파티를 생성했습니다.")
        return pid


def change(pid, uid, action, data, aid=None):
    # 잠금을 잡은 뒤 다시 읽는다. 중간에 거절되면 db.connection이 전부 되돌린다.
    with connection(True) as db:
        p = load(db, pid)
        rows = repo.roster(db, pid)
        if aid is not None:
            if action not in STEPS:
                abort(404)
            target = next((a for a in rows if a["id"] == aid), None)
            if not target:
                abort(404)
            if action in ("leave", "cancel"):
                if target["user_id"] != uid:
                    abort(403, "본인 신청만 변경할 수 있어요.")
            else:
                require_leader(p, uid)
            require_active(p)
            if action == "approve":
                require_space(db, p)
            if repo.transition(db, pid, aid, *STEPS[action]) != 1:
                abort(409, "현재 신청 상태에서는 처리할 수 없어요.")
            if action in ("approve", "leave", "kick"):
                name = target["nickname"]
                event = {"approve": name + "님이 파티에 참여했습니다.",
                         "leave": name + "님이 파티에서 탈퇴했습니다.",
                         "kick": "파티원 한 명이 강퇴되었습니다."}
                chat.system(db, pid, event[action])
                recalculate(db, pid)
            return

        if action == "apply":
            if uid == p["leader_id"]:
                abort(403, "본인 파티에는 신청할 수 없어요.")
            require_active(p)
            require_space(db, p)
            me = own(rows, uid)
            if me and me["status"] not in ("CANCELED", "LEFT"):
                abort(409, "이미 신청했거나 재신청할 수 없는 상태예요.")
            require_account(db, uid, p["game"])
            repo.apply(db, pid, uid, **rules.profile(data, p["game"], p["mode"]))
            return

        require_leader(p, uid)
        require_active(p)
        if action == "close":
            repo.expire(db, pid)
            repo.status(db, pid, "CLOSED")
            chat.system(db, pid, "파티가 종료되었습니다.")
        elif action == "edit":
            values = dict(data)
            for key in ("game", "mode"):
                rules.check(values.setdefault(key, p[key]) == p[key], key, "게임과 모드는 고정됩니다.")
            repo.edit(db, pid, rules.party(values))
            recalculate(db, pid)
        else:
            abort(404)
