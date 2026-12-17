from functools import wraps
from flask import Blueprint, g, request, redirect, render_template, session, flash
from werkzeug.exceptions import BadRequest
from ..services import auth

bp = Blueprint("auth", __name__)


def required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not g.user:
            flash("먼저 로그인해 주세요.")
            return redirect("/login", 303)
        return view(*args, **kwargs)
    return wrapper


def invalid(error, template, **context):
    field, message = error.description
    return render_template(template, errors={field: message}, **context), 400


@bp.route("/register", methods=["GET", "POST"])
@bp.route("/login", methods=["GET", "POST"])
def account():
    signup = request.path == "/register"
    if request.method == "POST":
        try:
            if signup:
                auth.register(request.form)
                flash("가입이 완료됐어요. 로그인해 주세요.")
                return redirect("/login", 303)
            uid = auth.login(request.form)
            session.clear()
            session["uid"] = uid
            return redirect("/", 303)
        except BadRequest as error:
            return invalid(error, "auth.html", signup=signup)
    return render_template("auth.html", signup=signup)


@bp.post("/logout")
@required
def logout():
    session.clear()
    return redirect("/", 303)
