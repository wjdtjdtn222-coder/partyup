import pytest
from app import db
from app.repositories import chat
from app.services import parties
from .test_party import app, client, BASE, P, post, apply, act, state

CHAT = "/api/parties/1/messages"
ACCOUNT = "/me/accounts/lol/"


def as_user(client, uid):
    with client.session_transaction() as session:
        session.clear()
        if uid:
            session["uid"] = uid
    return client


def get_chat(client, uid=1, suffix=""):
    return as_user(client,uid).get(CHAT+suffix)


def send(client, uid, text, code=201):
    post(client,uid,CHAT,code,dict(content=text))


def forbidden(client, uid):
    page = as_user(client,uid).get(P).get_data(as_text=True)
    assert "TestPlayer" not in page and 'id="chat"' not in page
    response = get_chat(client,uid)
    code = 403 if uid else 401
    assert response.status_code == code and b"TestPlayer" not in response.data
    send(client,uid,"차단 확인",code)


def test_T21(client):
    post(client,2,ACCOUNT+"delete")
    data = dict(game_nickname="  달빛 토끼 ", tagline=" KR2 ")
    for wrong in [dict(game_nickname=" "),dict(game_nickname="a@b"),dict(tagline="#KR"),
                  dict(tagline="  "),dict(game_nickname="두  칸")]:
        post(client,2,ACCOUNT+"create",400,data|wrong)
    post(client,2,ACCOUNT+"create",data=data)
    assert 'value="달빛 토끼"' in client.get("/me").get_data(as_text=True)
    post(client,2,ACCOUNT+"edit",data=dict(game_nickname="수정완료",tagline="KR3",user_id=1))
    with db.connection() as conn:
        assert tuple(conn.execute("SELECT game_nickname,tagline FROM game_accounts WHERE user_id=2 AND game='lol'").fetchone()) == ("수정완료","KR3")
    post(client,2,"/me/accounts/pubg/edit",data=dict(game_nickname="Lucky"))
    post(client,2,"/me/accounts/valorant/edit",data=data)


def test_T22(client):
    post(client,2,ACCOUNT+"create",409,dict(game_nickname="중복",tagline="KR2"))
    with db.connection() as conn:
        assert conn.execute("SELECT count(*) FROM game_accounts WHERE user_id=2 AND game='lol'").fetchone()[0] == 1


def test_T23(client):
    post(client,2,ACCOUNT+"delete")
    post(client,2,"/parties/new",400,BASE)
    apply(client,2,400)
    assert "/me#account-lol" in client.get(P).get_data(as_text=True)
    assert client.get("/api/parties").json["total"] == 1
    assert state()[2] == []


def test_T24(client):
    apply(client)
    for uid in [None,3,2]:
        forbidden(client,uid)
    assert b"TestPlayer" not in client.get("/api/parties").data
    act(client,"reject")
    forbidden(client,2)


def test_T25(client):
    apply(client)
    act(client)
    for uid in (1,2):
        page = as_user(client,uid).get(P).get_data(as_text=True)
        assert "TestPlayer1#KR1" in page and "TestPlayer2#KR1" in page
        assert len(get_chat(client,uid).json["members"]) == 2
    # 이전 버전에서 이미 만든 파티의 계정 미등록자
    with db.connection(True) as conn:
        conn.execute("DELETE FROM game_accounts WHERE user_id=2")
    assert "미등록" in client.get(P).get_data(as_text=True)


def test_T26(client,app):
    send(client,1,"모집 중")
    apply(client)
    act(client)
    send(client,2," 안녕하세요 ")
    send(client,2,"안녕하세요",409)
    items = get_chat(client).json["items"]
    assert items[-1]["nickname"] == "회원2" and items[-1]["content"] == "안녕하세요"
    assert not items[-1]["mine"] and items[-1]["type"] == "USER"
    app.config["WTF_CSRF_ENABLED"] = True
    send(client,2,"토큰 없음",400)


def test_T27(client):
    parties.create(3,BASE)
    send(client,1,"첫 파티에서만")
    other = "/api/parties/2/messages"
    assert as_user(client,1).get(other).status_code == 403
    post(client,1,other,403,dict(content="다른 파티"))
    assert "첫 파티에서만" not in str(as_user(client,3).get(other).json)


def test_T28(client):
    apply(client)
    act(client)
    act(client,"leave",2)
    forbidden(client,2)
    apply(client)
    act(client)
    act(client,"kick")
    forbidden(client,2)


def test_T29(client):
    apply(client)
    act(client)
    post(client,1,P+"/close")
    forbidden(client,1)
    forbidden(client,2)


def test_T30(client):
    for text in ["","  \n\t","가"*301]:
        send(client,1,text,400)
    send(client,1,"가"*300)
    assert len(get_chat(client).json["items"]) == 2


def test_T31(client):
    apply(client)
    act(client)
    act(client,code=409)
    post(client,1,P+"/edit",data=BASE)
    act(client,"leave",2)
    apply(client)
    act(client)
    act(client,"kick")
    post(client,1,CHAT,400,dict(content="공지",message_type="SYSTEM"))
    items = get_chat(client).json["items"]
    assert all(m["type"] == "SYSTEM" and m["nickname"] is None for m in items)
    assert [m["content"] for m in items] == [
        "회원1님이 파티를 생성했습니다.", "회원2님이 파티에 참여했습니다.",
        "현재 파티 인원이 모두 모였습니다.", "회원2님이 파티에서 탈퇴했습니다.",
        "파티원 모집을 다시 시작합니다.", "회원2님이 파티에 참여했습니다.",
        "현재 파티 인원이 모두 모였습니다.", "파티원 한 명이 강퇴되었습니다.",
        "파티원 모집을 다시 시작합니다."]


def test_T32(client,monkeypatch):
    apply(client)
    original = chat.system

    def fail(conn,pid,text):
        original(conn,pid,text)
        if "모두" in text:
            raise RuntimeError("마감 메시지 실패")

    monkeypatch.setattr(chat,"system",fail)
    with pytest.raises(RuntimeError,match="마감 메시지 실패"):
        act(client)
    assert state() == ("OPEN",1,["PENDING"])
    assert len(get_chat(client).json["items"]) == 1


def test_T33(client):
    with db.connection(True) as conn:
        for i in range(60):
            chat.send(conn,1,1,str(i))
    items = get_chat(client).json["items"]
    assert [m["content"] for m in items] == list(map(str,range(10,60)))
    query = "?after="+str(items[-1]["id"])
    assert get_chat(client,1,query).json["items"] == []
    send(client,1,"새 메시지")
    assert [m["content"] for m in get_chat(client,1,query).json["items"]] == ["새 메시지"]


def test_T34(client):
    text = "<img src=x onerror=alert(1)>"
    send(client,1,text)
    response = get_chat(client)
    assert response.is_json and response.json["items"][-1]["content"] == text
    assert text not in client.get(P).get_data(as_text=True)


def test_T35(client):
    post(client,1,ACCOUNT+"delete",409)
    apply(client)
    post(client,2,ACCOUNT+"delete",409)
    act(client)
    post(client,2,ACCOUNT+"delete",409)
    post(client,1,P+"/close")
    post(client,1,ACCOUNT+"delete")
    post(client,2,ACCOUNT+"delete")
