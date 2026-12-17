import sqlite3
from pathlib import Path
from contextlib import contextmanager
from flask import current_app


@contextmanager
def connection(write=False):
    db = sqlite3.connect(current_app.config["DATABASE"], timeout=5)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        # 쓰기 순서를 먼저 확보해야 마지막 자리를 동시에 승인하지 않는다.
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    from .migration import migrate, add_tables
    path = Path(current_app.config["DATABASE"])
    if path.exists() and path.stat().st_size:
        return migrate()
    with current_app.open_resource("schema.sql", "r", encoding="utf-8") as file:
        with connection() as db:
            db.executescript(file.read())
    with connection(True) as db:
        add_tables(db)
        db.execute("INSERT INTO seeds VALUES ('social-v1')")
