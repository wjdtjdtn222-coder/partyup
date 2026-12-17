from datetime import datetime, timedelta
from flask import abort
from ..db import connection
from ..repositories import chat, parties, accounts
from ..rules import CHAT_LIMIT


def allowed(db, p, uid):
    # 상세 화면와 메시지 API가 동일한 권한 규칙을 사용한다.
    return bool(uid and p["status"] in ("OPEN", "FULL") and
                (uid == p["leader_id"] or chat.approved(db, p["id"], uid)))


def require_member(db, pid, uid):
    p = parties.get(db, pid) or abort(404)
    if not allowed(db, p, uid):
        abort(403, "파티가 종료되었거나 참여 권한이 없습니다.")
    return p


def read(pid, uid, after):
    with connection() as db:
        p = require_member(db, pid, uid)
        if after is not None:
            if not after.isdecimal() or len(after) > 19 or int(after) >= 2**63:
                abort(400, "메시지 번호를 확인하세요.")
            after = int(after)
        items = []
        for row in chat.history(db, pid, after):
            local = datetime.fromisoformat(row["created_at"]) + timedelta(hours=9)
            items.append(dict(id=row["id"], content=row["content"], type=row["message_type"],
                              nickname=row["nickname"], mine=row["user_id"] == uid,
                              leader=row["user_id"] == p["leader_id"],
                              time=local.strftime("%m.%d %H:%M")))
        return dict(items=items, members=[dict(m) for m in accounts.members(db, pid)])


def send(pid, uid, data):
    with connection(True) as db:
        require_member(db, pid, uid)
        text = data.get("content", "").strip()
        if not text or len(text) > CHAT_LIMIT or "\x00" in text:
            abort(400, "메시지를 1~300자로 입력하세요.")
        if "message_type" in data or "type" in data:
            abort(400, "메시지 유형을 지정할 수 없어요.")
        if chat.duplicate(db, pid, uid, text):
            abort(409, "방금 보낸 메시지입니다.")
        chat.send(db, pid, uid, text)
