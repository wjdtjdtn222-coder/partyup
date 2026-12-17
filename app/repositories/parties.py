def browse(db, game, mode, q, open_only, page):
    where = " WHERE p.status != 'CLOSED'"
    params = []
    for field, value in [("game", game), ("mode", mode), ("status", "OPEN" if open_only else "")]:
        if value:
            where += f" AND p.{field}=?"
            params.append(value)
    # instr는 %와 _까지 문자 그대로 찾는다.
    where += " AND instr(lower(p.title),lower(?))>0"
    params.append(q)
    total = db.execute("SELECT count(*) FROM parties p" + where, params).fetchone()[0]
    rows = db.execute("""
        SELECT p.id,p.game,p.mode,p.title,p.mic,u.nickname leader,
               1+count(a.id) members,p.capacity,p.status
        FROM parties p JOIN users u ON u.id=p.leader_id
        LEFT JOIN applications a ON a.party_id=p.id AND a.status='APPROVED'
        """ + where + """
        GROUP BY p.id ORDER BY p.created_at DESC,p.id DESC LIMIT 10 OFFSET ?
        """, params + [(page-1)*10])
    return dict(items=[dict(row) for row in rows], total=total, page=page, page_size=10)


def get(db, pid):
    return db.execute("""SELECT p.*,u.nickname leader FROM parties p
        JOIN users u ON p.leader_id=u.id WHERE p.id=?""", (pid,)).fetchone()


def roster(db, pid):
    return db.execute("""SELECT a.*,u.nickname FROM applications a
        JOIN users u ON a.user_id=u.id WHERE party_id=? ORDER BY a.id""", (pid,)).fetchall()


def members(db, pid):
    return 1 + db.execute("""SELECT count(*) FROM applications
        WHERE party_id=? AND status='APPROVED'""", (pid,)).fetchone()[0]


def mine(db, uid):
    led = db.execute("SELECT * FROM parties WHERE leader_id=? ORDER BY id DESC", (uid,)).fetchall()
    history = db.execute("""SELECT p.*,a.status progress FROM applications a JOIN parties p
        ON a.party_id=p.id WHERE a.user_id=? ORDER BY a.updated_at DESC,a.id DESC""", (uid,)).fetchall()
    return led, history


def create(db, uid, values):
    return db.execute("""INSERT INTO parties(leader_id,game,mode,title,description,mic,capacity,
        position,tier,pubg_match,perspective) VALUES(:uid,:game,:mode,:title,:description,:mic,
        :capacity,:position,:tier,:pubg_match,:perspective)""", dict(values, uid=uid)).lastrowid


def edit(db, pid, values):
    db.execute("""UPDATE parties SET title=:title,description=:description,mic=:mic,capacity=:capacity,
        position=:position,tier=:tier,pubg_match=:pubg_match,perspective=:perspective WHERE id=:pid""",
        dict(values, pid=pid))


def status(db, pid, value):
    db.execute("UPDATE parties SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (value, pid))


def expire(db, pid):
    db.execute("""UPDATE applications SET status='EXPIRED',updated_at=CURRENT_TIMESTAMP
        WHERE party_id=? AND status='PENDING'""", (pid,))


def apply(db, pid, uid, position=None, tier=None):
    db.execute("""INSERT INTO applications(party_id,user_id,status,position,tier)
        VALUES(?,?,'PENDING',?,?) ON CONFLICT(party_id,user_id) DO UPDATE SET
        status='PENDING',position=excluded.position,tier=excluded.tier,updated_at=CURRENT_TIMESTAMP""",
        (pid, uid, position, tier))


def transition(db, pid, aid, before, after):
    return db.execute("""UPDATE applications SET status=?,updated_at=CURRENT_TIMESTAMP
        WHERE party_id=? AND id=? AND status=?""", (after, pid, aid, before)).rowcount
