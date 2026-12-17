"""프로젝트 루트에서 python -m tests.browser 로 실행한다."""
import os
import secrets
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server
from app import create_app, db
from app.seed import seed


def login(page, name):
    page.goto(root+"/login")
    page.fill("[name=username]", name)
    page.fill("[name=password]", password)
    page.click("button:text-is('로그인')")
    expect(page.locator("#count")).to_have_text("모집글 4개")


def check_game_column(page):
    expect(page.locator("th").nth(1)).to_have_text("게임 / 모드")
    cell = page.locator("tbody td:nth-child(2)").first
    expect(cell.locator(".game-name")).to_have_text("리그 오브 레전드")
    expect(cell.locator(".game-mode")).to_have_text("증바람")
    assert cell.evaluate("""cell => {
        const [name, mode] = cell.children
        return !cell.textContent.includes('·') &&
            name.scrollWidth <= name.clientWidth &&
            name.offsetHeight <= Math.ceil(parseFloat(getComputedStyle(name).lineHeight)) &&
            mode.getBoundingClientRect().top >= name.getBoundingClientRect().bottom &&
            parseFloat(getComputedStyle(mode).fontSize) < parseFloat(getComputedStyle(name).fontSize)
    }""")


def check_copy(pc, phone):
    pc.context.grant_permissions(["clipboard-read","clipboard-write"], origin=root)
    pc.locator(".copy").first.click()
    expect(pc.locator("#copy-result")).to_contain_text("복사했어요")
    assert pc.evaluate("navigator.clipboard.readText()") == "PartyLeader#KR1"
    phone.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined})")
    phone.locator(".copy").first.click()
    expect(phone.locator("#copy-result")).to_contain_text("직접 복사")
    assert phone.locator(".invite input").first.evaluate("e=>e.selectionStart===0 && e.selectionEnd===e.value.length")
    print("T36 전체 닉네임 복사와 수동 선택 성공")


def check_chat(pc, phone):
    for page in (pc,phone):
        page.locator("#chat").scroll_into_view_if_needed()
        expect(page.locator(".system")).to_have_count(3)
    pc.fill("#compose [name=content]","초대 보낼게요")
    pc.press("#compose [name=content]","Enter")
    expect(phone.locator(".message p")).to_have_text("초대 보낼게요",timeout=8000)
    # 전송 후 채팅을 HTML로 해석하지 않는지 실제 DOM에서 확인한다.
    text = "<img src=x onerror=alert(1)>"
    phone.fill("#compose [name=content]",text)
    phone.click("#compose button")
    expect(pc.locator(".message p").last).to_have_text(text,timeout=8000)
    expect(pc.locator("#messages img")).to_have_count(0)
    phone.reload()
    phone.locator("#chat").scroll_into_view_if_needed()
    expect(phone.locator(".mine p")).to_have_text(text)
    phone.wait_for_timeout(3200)
    expect(phone.locator(".message")).to_have_count(2)
    # 화면 밖에서는 반복 요청을 멈추고, 돌아왔을 때 통신 오류를 복구한다.
    phone.set_viewport_size({"width":390,"height":420})
    phone.evaluate("window.scrollTo(0,0)")
    phone.wait_for_timeout(400)
    assert phone.locator("#chat").evaluate("e=>e.getBoundingClientRect().top > innerHeight")
    requests = []
    phone.on("request", lambda r: requests.append(r.url) if "/messages" in r.url else None)
    phone.wait_for_timeout(3300)
    assert not requests
    phone.route("**/messages?after=*",lambda route:route.abort(),times=1)
    phone.locator("#chat").scroll_into_view_if_needed()
    expect(phone.locator("#retry-chat")).to_be_visible()
    phone.click("#retry-chat")
    expect(phone.locator("#retry-chat")).to_be_hidden()
    expect(phone.locator(".message")).to_have_count(2)
    phone.set_viewport_size({"width":390,"height":844})
    print("채팅 화면 밖 폴링 정지와 통신 오류 재시도 확인")
    print("T33·T34 채팅 중복 표시 및 XSS 차단 확인")


def check(browser):
    pc = browser.new_page(viewport={"width":1280,"height":800})
    phone_context = browser.new_context(viewport={"width":390,"height":844})
    phone = phone_context.new_page()
    for page in (pc,phone):
        page.set_default_timeout(5000)
    login(pc,"leader")
    login(phone,"guest")
    pc.goto(root+"/parties/4")
    phone.goto(root+"/parties/3")
    expect(phone.locator("#private-roster")).to_have_count(0)
    # 승인된 별도 세션에서 클립보드 미지원 환경을 재현한다.
    fallback = browser.new_page(viewport={"width":390,"height":844})
    login(fallback,"star")
    fallback.goto(root+"/parties/4")
    check_copy(pc,fallback)
    fallback.close()
    pc.goto(root)
    phone.goto(root)
    check_game_column(pc)
    check_game_column(phone)
    pc.click("[data-game=lol]")
    pc.click("[data-mode=aug_aram]")
    expect(pc.locator("#progress")).to_be_hidden()
    expect(pc.locator("tbody tr")).to_have_count(2)
    check_game_column(pc)
    Path("docs").mkdir(exist_ok=True)
    pc.screenshot(path="docs/board.png")
    phone.click("[data-game=lol]")
    phone.click("[data-mode=aug_aram]")
    expect(phone.locator("#progress")).to_be_hidden()
    check_game_column(phone)
    assert phone.locator(".scroll").evaluate("e=>e.scrollWidth>e.clientWidth")
    phone.screenshot(path="docs/mobile.png")
    phone.go_back()
    expect(phone.locator("[data-mode=aug_aram]")).not_to_have_class("active")
    # 이전 요청의 응답을 잡아 두었다가 다음 조회가 끝난 뒤 전달한다.
    pending = []
    pc.route("**/api/parties?**", lambda route: pending.append(route) if "mode=aram" in route.request.url else route.continue_())
    with pc.expect_request("**/api/parties?**mode=aram*"):
        pc.click("[data-mode=aram]")
    pc.click("[data-mode=aug_aram]")
    expect(pc.locator("#progress")).to_be_hidden()
    assert len(pending)==1
    pending[0].fulfill(response=pending[0].fetch())
    pc.wait_for_timeout(300)
    expect(pc.locator("tbody tr")).to_have_count(2)
    assert "mode=aug_aram" in pc.url
    print("T18 최신 검색 유지",flush=True)
    pc.unroute("**/api/parties?**")
    # 게임 변경과 모드 선택에서 각각 한 번씩 통신 실패를 재현한다.
    for selector in ("[data-game=pubg]", "[data-mode=duo]"):
        pc.route("**/api/parties?**", lambda route: route.abort(), times=1)
        pc.click(selector)
        expect(pc.locator("#progress")).to_contain_text("목록을 불러오지 못했어요")
        retry = pc.get_by_role("button", name="재시도")
        expect(retry).to_be_visible()
        for area in (".scroll", "#pages", "#count", "#empty"):
            expect(pc.locator(area)).to_be_hidden()
        failed_url = pc.url
        assert "game=pubg" in failed_url
        if selector == "[data-mode=duo]":
            assert "mode=duo" in failed_url
        with pc.expect_request("**/api/parties?**") as request:
            retry.click()
        assert request.value.url == failed_url.replace("/?", "/api/parties?")
        expect(pc).to_have_url(failed_url)
        expect(pc.locator("#progress")).to_be_hidden()
        expect(pc.locator(selector)).to_have_class("active")
        expect(pc.locator("#count")).to_be_visible()
        expect(pc.locator("#count")).to_have_text("모집글 1개")
        expect(pc.locator("tbody tr")).to_have_count(1)
        expect(pc.locator("tbody tr")).to_be_visible()
        expect(pc.locator("tbody .game-name")).to_have_text("배틀그라운드")
        expect(pc.locator("tbody .game-mode")).to_have_text("듀오")
        expect(pc.locator("#pages .active")).to_be_visible()
    plain = browser.new_page(java_script_enabled=False)
    plain.goto(root)
    plain.click("[data-game=lol]")
    plain.fill("[name=q]","한 자리")
    plain.click("#search button")
    expect(plain.locator("tbody tr")).to_have_count(1)
    print("T19 재시도 및 JS 없는 조회 성공",flush=True)
    for page in (pc,phone):
        page.fill("[name=q]","없는검색어")
        page.click("#search button")
        expect(page.locator("#empty")).to_be_visible()
        page.click("#empty a")
        expect(page.locator("tbody tr")).to_have_count(4)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.click(".heading a")
        page.select_option("[name=game]","pubg")
        expect(page.locator("[name=perspective]")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    pc.fill("[name=title]","테스트 듀오")
    pc.fill("textarea","시연")
    pc.click("#editor button")
    url = pc.url
    phone.goto(root)
    phone.fill("[name=q]","테스트 듀오")
    phone.click("#search button")
    phone.click("tbody a:text-is('테스트 듀오')")
    token = phone.locator("form[action$='/apply'] input[name=csrf_token]").input_value()
    phone.click("text=참여 신청")
    expect(phone.locator("main")).to_contain_text("내 신청 상태 · 대기")
    for path, code in [("apply",409), ("close",403)]:
        assert phone.request.post(url+"/"+path,form={"csrf_token":token}).status==code
    pc.reload()
    pc.click("button:text-is('승인')")
    expect(pc.locator(".FULL")).to_be_visible()
    phone.reload()
    check_chat(pc, phone)
    # 같은 계정의 다른 탭에서 탈퇴하면 기존 탭도 다음 조회에서 권한을 잃는다.
    stale = phone.context.new_page()
    stale.goto(url)
    stale.locator("#chat").scroll_into_view_if_needed()
    expect(stale.locator(".message")).to_have_count(2)
    phone.click("button:text-is('탈퇴')")
    expect(phone.locator(".OPEN")).to_be_visible()
    stale.bring_to_front()
    expect(stale.locator("#chat")).to_have_count(0,timeout=8000)
    expect(stale.locator("#private-roster")).to_have_count(0)
    print("T37 두 세션 송수신 및 탈퇴 후 기존 탭 정보 제거 확인")
    pc.reload()
    pc.on("dialog",lambda dialog:dialog.accept())
    pc.click("text=파티 종료")
    expect(pc.locator(".CLOSED")).to_be_visible()
    print("PC·모바일 생성 검색 신청 중복409 권한403 승인 마감 탈퇴 재모집 종료 성공")


with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
    password = os.environ["DEMO_PASSWORD"] = secrets.token_hex(10)
    app = create_app(dict(DATABASE=Path(folder)/"browser.db",SECRET_KEY=secrets.token_hex()))
    with app.app_context():
        db.init_db()
        seed()
        seed()
    server = make_server("127.0.0.1",0,app,threaded=True)
    root = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser = playwright.chromium.launch(channel="msedge")
    try:
        check(browser)
    finally:
        browser.close()
        server.shutdown()
