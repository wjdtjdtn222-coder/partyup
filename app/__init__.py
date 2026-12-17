import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, g, session, request, render_template, abort
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.exceptions import HTTPException
from . import db, rules
from .repositories.auth import current
from .seed import seed
from .migration import migrate


def create_app(config=None):
    load_dotenv()
    app = Flask(__name__)
    Path(app.instance_path).mkdir(exist_ok=True)
    app.config.update(SECRET_KEY=os.getenv("SECRET_KEY"), SESSION_COOKIE_SAMESITE="Lax",
                      DATABASE=Path(app.instance_path) / "party.db")
    app.config.update(config or {})
    if not app.secret_key:
        raise RuntimeError("SECRET_KEY 환경변수가 필요합니다.")
    CSRFProtect(app)
    app.json.sort_keys = False
    app.cli.command("init-db")(db.init_db)
    app.cli.command("migrate")(migrate)
    app.cli.command("seed")(seed)
    from .controllers import auth, parties, accounts, chat
    app.register_blueprint(accounts.bp)
    app.register_blueprint(chat.bp)
    app.jinja_env.globals.update(chat_limit=rules.CHAT_LIMIT, name_limit=rules.GAME_NAME_LIMIT,
                                 tag_limit=rules.TAG_LIMIT)
    app.register_blueprint(auth.bp)
    app.register_blueprint(parties.bp)
    app.jinja_env.globals.update(games=rules.GAMES, hidden_modes=rules.HIDDEN,
                                 labels=rules.STATUS, limits=rules.LIMITS, mics=rules.MICS)

    @app.template_filter("kst")
    def kst(value):
        return (datetime.fromisoformat(value) + timedelta(hours=9)).strftime("%Y.%m.%d %H:%M")

    @app.before_request
    def identify():
        g.user = None
        if "uid" in session:
            with db.connection() as conn:
                g.user = current(conn, session["uid"])
        if any(isinstance(v, int) and v >= 2**63 for v in (request.view_args or {}).values()):
            abort(404)

    @app.errorhandler(sqlite3.OperationalError)
    def database_error(error):
        if "locked" in str(error):
            return render_template("error.html", message="처리 중입니다. 잠시 후 다시 시도하세요."), 503
        app.logger.exception("DB 오류")
        return render_template("error.html", message="저장소에 연결할 수 없어요."), 500

    @app.after_request
    def private_response(response):
        if request.blueprint in ("accounts", "chat") or request.path.startswith("/parties/"):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.errorhandler(HTTPException)
    def error_page(error):
        if request.path == "/api/parties" and error.code == 400:
            return {"error": {"code": "INVALID_FILTER", "message": "검색 조건을 확인해 주세요."}}, 400
        message = {400: "입력값을 확인하세요.", 403: "접근 권한이 없어요.",
                   404: "찾을 수 없어요.", 405: "허용되지 않는 요청입니다."}.get(error.code, "요청 처리에 실패했어요.")
        if isinstance(error, CSRFError):
            message = "요청이 만료되었어요. 화면을 새로고침하세요."
        elif isinstance(error.description, str) and error.description != type(error).description:
            message = error.description
        if request.blueprint == "chat":
            return {"error": message}, error.code
        return render_template("error.html", message=message), error.code

    return app
