import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from werkzeug.exceptions import BadRequest, Conflict
from werkzeug.security import check_password_hash

from app import create_app, db, rules
from app.repositories import auth, parties as repo
from app.services import parties

BASE = dict(game="lol", mode="aug_aram", capacity="2", mic="선택", title="증바람 %_", description="같이 해요")
P = "/parties/1"


@pytest.fixture
def app(tmp_path):
    application = create_app(dict(TESTING=True, DATABASE=tmp_path/"test.db",
                                  SECRET_KEY=secrets.token_hex(), WTF_CSRF_ENABLED=False))
    with application.app_context():
        db.init_db()
        with db.connection(True) as conn:
            for i in range(1, 6):
                auth.create(conn, f"user{i}", f"회원{i}", "unused")
                for game in rules.GAMES:
                    conn.execute("""INSERT INTO game_accounts(user_id,game,game_nickname,tagline)
                                    VALUES(?,?,?,?)""", (i, game, f"TestPlayer{i}",
                                                        None if game == "pubg" else "KR1"))
        parties.create(1, BASE)
        yield application


@pytest.fixture
def client(app):
    return app.test_client()


def post(c, uid, path, expected=303, data=None):
    with c.session_transaction() as session:
        session["uid"] = uid
    response = c.post(path, data=data)
    assert response.status_code == expected, response.get_data(as_text=True)


def apply(c, uid=2, code=303):
    post(c, uid, P+"/apply", code, dict(position="미드", tier="실버"))


def act(c, action="approve", uid=1, code=303, aid=1):
    post(c, uid, f"{P}/applications/{aid}/{action}", code)


def state():
    # 매번 새 연결에서 커밋된 결과를 확인한다.
    with db.connection() as conn:
        return (repo.get(conn, 1)["status"], repo.members(conn, 1),
                [a["status"] for a in repo.roster(conn, 1)])


def test_T01(client):
    password = secrets.token_hex(8)
    data = dict(username="Game", nickname="게이머", password=password, confirm=password)
    assert client.post("/register", data=data).status_code == 303
    for change in [dict(username="other"), dict(nickname="다른이")]:
        assert client.post("/register", data=data | change).status_code == 400
    with db.connection() as conn:
        assert check_password_hash(auth.find(conn,"game")["password_hash"], password)
    assert client.post("/login", data=data).status_code == 303
    assert client.get("/me").status_code == 200


def test_T02(app, client):
    assert client.post("/parties/new", data=BASE).location == "/login"
    app.config["WTF_CSRF_ENABLED"] = True
    post(client, 1, "/parties/new", 400, BASE)
    assert client.get("/api/parties").json["total"] == 1


def test_T03(client):
    for game, spec in rules.GAMES.items():
        for mode, (_, limit) in spec["modes"].items():
            data = dict(BASE, game=game, mode=mode, capacity=str(limit), tier="골드",
                        perspective="1인칭", pubg_match="일반전")
            post(client, 1, "/parties/new", data=data)
            post(client, 1, "/parties/new", 400, dict(data, capacity=str(limit+1)))
    post(client, 1, "/parties/new", 400, dict(BASE, game="pubg"))
    apply(client)
    with db.connection() as conn:
        for row in [*conn.execute("SELECT * FROM parties WHERE mode='aug_aram'"), *repo.roster(conn,1)]:
            assert row["tier"] is row["position"] is None


def test_T04(client):
    for _ in range(10):
        parties.create(1, BASE)
    parties.create(1, dict(BASE, title="증바람 다른 글"))
    query = dict(game="lol", mode="aug_aram", q="증바람 %_", page=2)
    for _ in range(2):
        result = client.get("/api/parties", query_string=query).json
        assert result["total"] == 11 and result["items"][0]["id"] == 1
        assert "증바람 %_" in client.get("/", query_string=query).get_data(as_text=True)


def test_T05(client):
    apply(client, 1, 403)
    apply(client)
    apply(client, 2, 409)
    assert state() == ("OPEN",1,["PENDING"])


def test_T06(client):
    apply(client)
    parties.create(3, BASE)
    act(client,"cancel",3,403)
    act(client,"approve",3,403)
    for action in ("edit","close"):
        post(client,3,P+"/"+action,403,BASE)
    post(client,3,"/parties/2/applications/1/approve",404)
    assert state() == ("OPEN",1,["PENDING"])


def test_T07(client):
    apply(client)
    act(client,"cancel",2)
    act(client,code=409)
    apply(client)
    assert state()[2] == ["PENDING"]


def test_T08(client):
    apply(client)
    act(client)
    act(client,code=409)
    apply(client,3,409)
    assert state() == ("FULL",2,["APPROVED"])


def test_T09(client):
    apply(client)
    act(client)
    act(client,"leave",2)
    assert state()[0] == "OPEN"
    apply(client)
    act(client)
    act(client,"kick")
    apply(client,2,409)
    assert state() == ("OPEN",1,["KICKED"])


def test_T10(client):
    apply(client)
    act(client,"kick",code=409)
    act(client,"reject")
    apply(client,2,409)
    assert state()[2] == ["REJECTED"]


def test_T11(client):
    apply(client)
    act(client)
    for size, status in [(4,"OPEN"),(2,"FULL"),(4,"OPEN")]:
        post(client,1,P+"/edit",data=dict(BASE,capacity=str(size)))
        assert state()[0] == status
    apply(client,3)
    act(client,aid=2)
    post(client,1,P+"/edit",400,BASE)
    with db.connection() as conn:
        assert repo.get(conn,1)["capacity"] == 4


def test_T12(client):
    apply(client)
    apply(client,3)
    act(client)
    post(client,1,P+"/close")
    act(client,"leave",2,409)
    post(client,1,P+"/edit",409,BASE)
    apply(client,4,409)
    assert state() == ("CLOSED",2,["APPROVED","EXPIRED"])


def test_T13(app,client):
    apply(client)
    apply(client,3)
    start = Barrier(2)

    def approve(aid):
        with app.app_context():
            start.wait(timeout=5)
            try:
                parties.change(1,1,"approve",{},aid)
                return 303
            except Conflict:
                return 409

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(approve,[1,2])) == [303,409]
    status, count, rows = state()
    assert (status,count,sorted(rows)) == ("FULL",2,["APPROVED","PENDING"])


def test_T14(client,monkeypatch):
    apply(client)

    def fail(conn,pid):
        assert repo.members(conn,pid) == 2
        raise RuntimeError("테스트 중단")

    monkeypatch.setattr(parties,"recalculate",fail)
    with pytest.raises(RuntimeError,match="테스트 중단"):
        act(client)
    assert state() == ("OPEN",1,["PENDING"])


def test_T15(client):
    apply(client)
    post(client,1,P+"/close")
    with client.session_transaction() as session:
        session["uid"] = 3
    assert client.get(P).status_code == 403
    assert not client.get("/api/parties").json["items"]


def test_T16():
    for game,spec in rules.GAMES.items():
        for mode,(_,maximum) in spec["modes"].items():
            data = dict(BASE, game=game, mode=mode, pubg_match="경쟁전", perspective="3인칭")
            for size in (2,maximum):
                assert rules.party(dict(data,capacity=size))["capacity"] == size
            for size in (1,maximum+1):
                with pytest.raises(BadRequest):
                    rules.party(dict(data,capacity=size))


def test_T17(client):
    api = "/api/parties"
    response = client.get(api+"?game=lol&mode=aug_aram&open_only=1")
    assert response.status_code == 200
    assert response.json == dict(total=1,page=1,page_size=10,items=[
        dict(id=1,game="lol",mode="aug_aram",title=BASE["title"],mic="선택",
             leader="회원1",members=1,capacity=2,status="OPEN")])
    assert client.get(api+"?q=none").json == dict(total=0,page=1,page_size=10,items=[])
    for q in ("mode=aram","page=0","open_only=yes","game=pubg&mode=aram","q="+"x"*61):
        response = client.get(api+"?"+q)
        assert response.status_code == 400
        assert response.json == {"error":{"code":"INVALID_FILTER","message":"검색 조건을 확인해 주세요."}}
