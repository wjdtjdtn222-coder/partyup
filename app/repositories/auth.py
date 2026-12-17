def find(db, username):
    return db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()


def current(db, uid):
    return db.execute("SELECT id,nickname FROM users WHERE id=?", (uid,)).fetchone()


def taken(db, nickname):
    return db.execute("SELECT 1 FROM users WHERE nickname=?", (nickname,)).fetchone()


def create(db, name, nick, hashed):
    return db.execute("INSERT INTO users(username,nickname,password_hash) VALUES(?,?,?)",
                      (name, nick, hashed)).lastrowid
