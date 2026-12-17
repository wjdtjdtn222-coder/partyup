def all_for(db, uid):
    rows = db.execute("SELECT * FROM game_accounts WHERE user_id=?", (uid,))
    return {row["game"]: dict(row) for row in rows}


def exists(db, uid, game):
    return db.execute("SELECT 1 FROM game_accounts WHERE user_id=? AND game=?",
                      (uid, game)).fetchone() is not None


def in_use(db, uid, game):
    return db.execute("""SELECT 1 FROM parties p
        WHERE p.game=? AND p.status!='CLOSED' AND (p.leader_id=? OR EXISTS (
            SELECT 1 FROM applications a WHERE a.party_id=p.id AND a.user_id=?
            AND a.status IN ('APPROVED','PENDING'))) LIMIT 1""", (game, uid, uid)).fetchone()


def save(db, uid, game, name, tag, editing):
    if editing:
        db.execute("""UPDATE game_accounts SET game_nickname=?,tagline=?,updated_at=CURRENT_TIMESTAMP
                      WHERE user_id=? AND game=?""", (name, tag, uid, game))
    else:
        db.execute("INSERT INTO game_accounts(user_id,game,game_nickname,tagline) VALUES(?,?,?,?)",
                   (uid, game, name, tag))


def delete(db, uid, game):
    db.execute("DELETE FROM game_accounts WHERE user_id=? AND game=?", (uid, game))


def members(db, pid):
    # 승인된 신청만 조인하고, 기존 미등록 파티원은 LEFT JOIN으로 남긴다.
    return db.execute("""SELECT u.nickname,u.id=p.leader_id AS leader,
        a.position,a.tier,g.game_nickname,g.tagline
        FROM parties p JOIN users u ON u.id=p.leader_id OR u.id IN (
            SELECT user_id FROM applications WHERE party_id=p.id AND status='APPROVED')
        LEFT JOIN applications a ON a.party_id=p.id AND a.user_id=u.id
        LEFT JOIN game_accounts g ON g.user_id=u.id AND g.game=p.game
        WHERE p.id=? ORDER BY leader DESC,a.id""", (pid,)).fetchall()
