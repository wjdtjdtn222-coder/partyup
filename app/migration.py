"""기존 데이터는 그대로 두고 게임 계정과 채팅 저장 공간만 추가한다."""
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from flask import current_app
from .db import connection
from .seed import demo_accounts


def add_tables(db):
    # executescript는 기존 트랜잭션을 먼저 커밋하므로 문장별로 실행한다.
    with current_app.open_resource("social.sql", "r", encoding="utf-8") as file:
        statement = ""
        for line in file:
            statement += line
            if sqlite3.complete_statement(statement):
                db.execute(statement)
                statement = ""
        if statement.strip():
            raise ValueError("SQL 파일이 완성되지 않았습니다.")


def migrate():
    path = Path(current_app.config["DATABASE"])
    if not path.is_file():
        raise RuntimeError("기존 DB가 없습니다. 새 설치만 init-db를 사용하세요.")
    with connection(True) as db:
        if db.execute("SELECT 1 FROM seeds WHERE name='social-v1'").fetchone():
            print("이미 적용된 버전입니다.")
            return
        # 쓰기 잠금 중 별도 읽기 연결로 일관된 백업을 남긴다.
        backup = path.with_name("before-social-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".db")
        with closing(sqlite3.connect(path)) as source, closing(sqlite3.connect(backup)) as dest:
            source.backup(dest)
            if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("백업 검증 실패")
        print("백업", backup)
        add_tables(db)
        if db.execute("SELECT 1 FROM seeds WHERE name='demo'").fetchone():
            demo_accounts(db)
        db.execute("INSERT INTO seeds VALUES ('social-v1')")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("외래키 검증 실패")
    print("게임 계정과 채팅 테이블 추가 완료")
