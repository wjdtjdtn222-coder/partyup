def approved(db, pid, uid):
    return db.execute("""SELECT 1 FROM applications WHERE party_id=? AND user_id=?
        AND status='APPROVED'""", (pid, uid)).fetchone() is not None


def history(db, pid, after):
    sql = """SELECT m.id,m.content,m.message_type,m.created_at,m.user_id,u.nickname
        FROM party_messages m LEFT JOIN users u ON u.id=m.user_id WHERE m.party_id=?"""
    if after is None:
        rows = db.execute(sql + " ORDER BY m.id DESC LIMIT 50", (pid,)).fetchall()
        return rows[::-1]
    return db.execute(sql + " AND m.id>? ORDER BY m.id LIMIT 50", (pid, after)).fetchall()


def duplicate(db, pid, uid, text):
    last = db.execute("""SELECT content,created_at >= datetime('now','-3 seconds') recent
        FROM party_messages WHERE party_id=? AND user_id=? ORDER BY id DESC LIMIT 1""",
        (pid, uid)).fetchone()
    return last and last["recent"] and last["content"] == text


def send(db, pid, uid, text):
    db.execute("""INSERT INTO party_messages(party_id,user_id,message_type,content)
                  VALUES(?,?,'USER',?)""", (pid, uid, text))


def system(db, pid, text):
    db.execute("""INSERT INTO party_messages(party_id,message_type,content)
                  VALUES(?,'SYSTEM',?)""", (pid, text))
