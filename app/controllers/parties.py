from flask import Blueprint, request, render_template, redirect, g, flash
from werkzeug.exceptions import BadRequest
from ..services import parties, accounts
from .auth import required, invalid

bp = Blueprint("parties", __name__)


@bp.get("/api/parties")
@bp.get("/")
def index():
    result, filters = parties.browse(request.args)
    if request.path == "/api/parties":
        return result
    return render_template("index.html", result=result, f=filters)


@bp.get("/parties/<int:pid>")
def detail(pid):
    uid = g.user["id"] if g.user else None
    return render_template("detail.html", **parties.detail(pid, uid))


def done(pid):
    flash("처리되었습니다.")
    return redirect(f"/parties/{pid}", 303)


@bp.route("/parties/new", methods=["GET", "POST"])
@bp.route("/parties/<int:pid>/edit", methods=["GET", "POST"])
@required
def form(pid=None):
    uid = g.user["id"]
    p = parties.detail(pid, uid, True)["p"] if pid is not None else None
    registered = list(accounts.mine(uid))
    values = dict(p or {})
    if request.method == "POST":
        values.update(request.form)
        try:
            if p:
                parties.change(pid, uid, "edit", request.form)
            else:
                pid = parties.create(uid, request.form)
            return done(pid)
        except BadRequest as error:
            if p:
                values.update(game=p["game"], mode=p["mode"])
            return invalid(error, "form.html", p=p, v=values, registered=registered)
    return render_template("form.html", p=p, v=values, registered=registered)


@bp.post("/parties/<int:pid>/apply", defaults={"action": "apply"})
@bp.post("/parties/<int:pid>/close", defaults={"action": "close"})
@bp.post("/parties/<int:pid>/applications/<int:aid>/<action>")
@required
def update(pid, action, aid=None):
    uid = g.user["id"]
    try:
        parties.change(pid, uid, action, request.form, aid)
    except BadRequest as error:
        return invalid(error, "detail.html", **parties.detail(pid, uid))
    return done(pid)
