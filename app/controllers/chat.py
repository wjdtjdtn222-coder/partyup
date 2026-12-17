from flask import Blueprint, g, request, abort
from ..services import chat

bp = Blueprint("chat", __name__)


@bp.route("/api/parties/<int:pid>/messages", methods=["GET", "POST"])
def messages(pid):
    if not g.user:
        abort(401, "다시 로그인하세요.")
    uid = g.user["id"]
    if request.method == "POST":
        chat.send(pid, uid, request.form)
        return {"sent": True}, 201
    return chat.read(pid, uid, request.args.get("after"))
