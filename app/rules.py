import re
from flask import abort

GAMES = {
    "lol": dict(name="리그 오브 레전드", modes={
        "normal": ["일반", 5], "solo": ["솔로/듀오", 2], "flex": ["자유랭크", 5],
        "aram": ["칼바람", 5], "aug_aram": ["증바람", 5]},
        roles=["상관없음", "탑", "정글", "미드", "원딜", "서포터"]),
    "pubg": dict(name="배틀그라운드", modes={"duo": ["듀오", 2], "squad": ["스쿼드", 4]},
                 roles=[], matches=["일반전", "경쟁전"], views=["1인칭", "3인칭"]),
    "valorant": dict(name="발로란트", modes={"normal": ["일반전", 5], "rank": ["경쟁전", 5]},
                     roles=["상관없음", "타격대", "척후대", "전략가", "감시자"])
}
HIDDEN = ["aram", "aug_aram"]
CHAT_LIMIT = 300
GAME_NAME_LIMIT = 20
TAG_LIMIT = 8
MICS = ["선택", "필수"]
LIMITS = dict(title=60, description=500, tier=20, nickname=12, username=20, password=128)
STATUS = dict(OPEN="모집 중", FULL="모집 마감", CLOSED="종료", PENDING="대기",
              APPROVED="승인", CANCELED="취소", LEFT="탈퇴", REJECTED="거절",
              KICKED="강퇴", EXPIRED="만료")


def check(ok, field, message):
    if not ok:
        abort(400, description=(field, message))


def game_account(data, game):
    name = data.get("game_nickname", "").strip()
    tag = data.get("tagline", "").strip()
    # 이메일, 구분자, 제어 문자와 연속 공백은 허용하지 않는다.
    valid = all(c.isalnum() or c in " _-" for c in name)
    check(2 <= len(name) <= GAME_NAME_LIMIT and valid and "  " not in name
          and any(c.isalnum() for c in name), "game_nickname",
          "문자·숫자·밑줄·하이픈·단일 공백을 사용해 2~20자로 입력하세요.")
    if game == "pubg":
        check(not tag, "game_nickname", "배틀그라운드는 태그라인을 사용하지 않아요.")
        return name, None
    check(2 <= len(tag) <= TAG_LIMIT and tag.isalnum(), "tagline",
          "# 없이 문자와 숫자 2~8자를 입력하세요.")
    return name, tag


def account(data):
    name = data.get("username", "").strip()
    nick = data.get("nickname", "").strip()
    password = data.get("password", "")
    check(re.fullmatch(r"[A-Za-z0-9_]{4,20}", name), "username", "영문, 숫자, 밑줄 4~20자를 입력하세요.")
    check(2 <= len(nick) <= LIMITS["nickname"], "nickname", "2~12자로 입력하세요.")
    check(8 <= len(password) <= LIMITS["password"], "password", "8~128자로 입력하세요.")
    check(password == data.get("confirm"), "confirm", "비밀번호가 일치하지 않아요.")
    return name.lower(), nick, password


def profile(data, game, mode):
    # 숨긴 필드는 조작해서 보내더라도 저장하지 않는다.
    if mode in HIDDEN:
        return dict(position=None, tier=None)
    roles = GAMES[game]["roles"]
    position = data.get("position", "상관없음") if roles else None
    check(not roles or position in roles, "position", "포지션을 확인하세요.")
    tier = data.get("tier", "").strip()
    check(len(tier) <= LIMITS["tier"], "tier", "20자까지 입력하세요.")
    return dict(position=position, tier=tier or None)


def party(data):
    game, mode = data.get("game"), data.get("mode")
    check(game in GAMES, "game", "게임을 선택하세요.")
    spec = GAMES[game]
    check(mode in spec["modes"], "mode", "게임에 맞는 모드를 선택하세요.")
    maximum = spec["modes"][mode][1]
    size = data.get("capacity", "")
    check(str(size) in map(str, range(2, maximum + 1)), "capacity", f"2~{maximum}명을 선택하세요.")
    mic = data.get("mic")
    check(mic in MICS, "mic", "마이크 조건을 선택하세요.")
    result = dict(game=game, mode=mode, capacity=int(size), mic=mic, **profile(data, game, mode))
    for key, minimum in [("title", 2), ("description", 1)]:
        value = data.get(key, "").strip()
        check(minimum <= len(value) <= LIMITS[key], key, f"{minimum}~{LIMITS[key]}자로 입력하세요.")
        result[key] = value
    for key, options in [("pubg_match", "matches"), ("perspective", "views")]:
        result[key] = data.get(key) if options in spec else None
        check(options not in spec or result[key] in spec[options], key, "필수 조건을 선택하세요.")
    return result


def filters(args):
    game, mode = args.get("game", ""), args.get("mode", "")
    q, page = args.get("q", ""), args.get("page", "1")
    flag = args.get("open_only", "0")
    if ((game and game not in GAMES) or (mode and (not game or mode not in GAMES[game]["modes"]))
            or len(q) > LIMITS["title"] or flag not in ("0", "1")
            or not re.fullmatch("[0-9]{1,17}", page) or int(page) < 1):
        abort(400, "검색 조건을 확인해 주세요.")
    return dict(game=game, mode=mode, q=q, page=int(page), open_only=int(flag))
