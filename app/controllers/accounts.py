from flask import Blueprint, flash, g, redirect, request, render_template
from werkzeug.exceptions import BadRequest
from .auth import required
from ..services import accounts, parties

bp = Blueprint("accounts", __name__)


@bp.get("/me")
@required
def mine():
    return page()


def page(**context):
    uid = g.user["id"]
    return render_template("me.html", accounts=accounts.mine(uid), sections=parties.mine(uid), **context)


@bp.post("/me/accounts/<game>/<action>")
@required
def change(game, action):
    try:
        accounts.change(g.user["id"], game, action, request.form)
    except BadRequest as error:
        field, message = error.description
        return page(invalid_game=game, errors={field: message}), 400
    flash("게임 계정을 삭제했습니다." if action == "delete" else "게임 계정을 저장했습니다.")
    return redirect("/me#account-" + game, 303)
