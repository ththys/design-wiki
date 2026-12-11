import json
"""디자인 위키 스모크 테스트 (이 브라우저 저장 모드: 주소 뒤 ?local)
실행: python tests/smoke_test.py
"""
import http.server, threading, functools, os, sys, json, tempfile
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
H.log_message = lambda *a: None
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/index.html?local"
fails = []
def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  [{info}]"))
    if not ok: fails.append(name)

def type_ko(pg, text):
    pg.keyboard.insert_text(text)

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1400, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL); pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_timeout(300)
    check("처음 화면: 개요·빈 트리", "첫 페이지를 만들어 보세요" in pg.inner_text("#main") and "아직 페이지가 없어요" in pg.inner_text("#tree"))

    # 1) 페이지 만들기 + 서식
    pg.click("#createBtn"); pg.wait_for_timeout(200)
    pg.fill("#edTitle", "전투 기획 개요"); pg.click("#ed")
    type_ko(pg, "## "); pg.keyboard.press("Backspace"); pg.keyboard.type(" "); pg.wait_for_timeout(50)
    pg.evaluate("document.querySelector('#ed').innerHTML='<p><br></p>'")
    pg.click("#ed"); pg.keyboard.type("## "); type_ko(pg, "핵심 규칙"); pg.keyboard.press("Enter")
    type_ko(pg, "공격은 가드로 막는다."); pg.keyboard.press("Enter")
    pg.keyboard.type("[] "); type_ko(pg, "보스 패턴 정리"); pg.keyboard.press("Enter"); type_ko(pg, "밸런스 확인"); pg.keyboard.press("Enter"); pg.keyboard.press("Enter")
    pg.click('[data-act="table"]'); pg.wait_for_timeout(100); type_ko(pg, "이름")
    has_tbl_bar = pg.locator(".tblbar").count() == 1
    pg.click('.tblbar [data-t="ra"]'); pg.wait_for_timeout(50)
    rows = pg.evaluate("document.querySelector('#ed table').rows.length")
    pg.click("#edSave"); pg.wait_for_timeout(300)
    doc = pg.inner_html("#pDoc")
    check("새 페이지 게시: 제목·소제목·할 일·표", "#/p/" in pg.evaluate("location.hash") and ">핵심 규칙</h2>" in doc and 'class="check"' in doc and "<table" in doc and rows == 4 and has_tbl_bar, f"{rows},{has_tbl_bar},{doc[:300]}")
    pid = pg.evaluate("location.hash.split('/')[2]")
    check("트리에 표시", pg.locator(f'.trow[data-row="{pid}"]').count() == 1)

    # 2) 하위 페이지 + [[링크]]
    pg.locator(f'.trow[data-row="{pid}"]').hover(); pg.click(f'[data-tadd="{pid}"]'); pg.wait_for_timeout(200)
    pg.fill("#edTitle", "보스 A"); pg.click("#ed"); type_ko(pg, "참고: "); pg.keyboard.type("[["); pg.wait_for_timeout(100)
    picker = pg.locator("#pick button").count() >= 1
    type_ko(pg, "전투"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
    link_ok = pg.locator('#ed a.plink[data-page="%s"]' % pid).count() == 1
    pg.click("#edSave"); pg.wait_for_timeout(300)
    cid = pg.evaluate("location.hash.split('/')[2]")
    crumbs = pg.inner_text(".crumbs")
    check("하위 페이지·경로·[[링크]]", picker and link_ok and "전투 기획 개요" in crumbs, f"{picker},{link_ok},{crumbs}")
    pg.click(f'#pDoc a.plink'); pg.wait_for_timeout(300)
    check("링크한 곳 목록은 숨김", "이 페이지를 링크한 곳" not in pg.inner_text("#main"))
    check("하위 페이지 목록", "보스 A" in pg.inner_text("#main"))

    # 3) 수정 → 기록 → 되돌리기
    pg.click("#pEdit"); pg.wait_for_timeout(200)
    pg.fill("#edTitle", "전투 기획 개요 v2"); pg.click("#edSave"); pg.wait_for_timeout(300)
    check("수정 저장·버전", "버전 2" in pg.inner_text(".byline") and pg.inner_text(".ptitle") == "전투 기획 개요 v2")
    pg.click("#pMore"); pg.locator(".menu button", has_text="수정 기록").click(); pg.wait_for_timeout(300)
    n = pg.locator("#hl button").count()
    pg.locator("#hl button").nth(1).click(); pg.click("#hRestore"); pg.wait_for_timeout(300)
    check("수정 기록·되돌리기", n == 2 and pg.inner_text(".ptitle") == "전투 기획 개요" and "버전 3" in pg.inner_text(".byline"), str(n))

    # 4) 댓글
    pg.click("#cIn"); pg.keyboard.type("좋아요 확인했어요"); pg.click("[data-cadd]"); pg.wait_for_timeout(300)
    check("댓글 등록", "좋아요 확인했어요" in pg.inner_text("#cmtList"))
    pg.click("[data-cdel]"); pg.wait_for_timeout(100); pg.click("#askOk"); pg.wait_for_timeout(300)
    check("댓글 삭제", "좋아요 확인했어요" not in pg.inner_text("#cmtList"))

    # 5) 검색
    pg.fill("#q", "가드"); pg.wait_for_timeout(150)
    sr = pg.inner_text("#sres")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(200)
    check("검색(본문 글자)", "전투 기획 개요" in sr and "검색 결과" in pg.inner_text("#main"), sr)

    # 6) 트리 끌어 옮기기: 보스 A를 최상위 뒤로
    pg.goto(URL + "#/"); pg.wait_for_timeout(200)
    pg.locator(f'[data-tw="{pid}"]').click(); pg.wait_for_timeout(100)
    if pg.locator(f'.trow[data-row="{cid}"]').count() == 0: pg.locator(f'[data-tw="{pid}"]').click(); pg.wait_for_timeout(100)
    src = pg.locator(f'.trow[data-row="{cid}"]'); dst = pg.locator(f'.trow[data-row="{pid}"]')
    bb = dst.bounding_box()
    src.drag_to(dst, target_position={"x": 40, "y": bb["height"] - 3}); pg.wait_for_timeout(300)
    par = pg.evaluate(f"(JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p=>p.id==='{cid}')||{{}}).parent")
    check("트리 끌어서 옮기기(최상위로)", par is None, str(par))

    # 7) 임시 저장 + 나가기 확인
    pg.goto(URL + f"#/p/{pid}/edit"); pg.wait_for_timeout(200)
    pg.click("#ed"); pg.keyboard.press("End"); type_ko(pg, "임시 글"); pg.wait_for_timeout(4300)
    draft = pg.evaluate(f"!!localStorage.getItem('wiki-draft:{pid}')")
    check("4초마다 임시 저장", draft)
    pg.click("#edCancel"); pg.wait_for_timeout(200); asked = pg.locator("#askOk").count() == 1
    pg.click("[data-close]"); pg.wait_for_timeout(100)
    check("저장 안 하고 닫으면 묻기 (화면 안 창)", asked and pg.locator("#ed").count() == 1)

    # 8) 패널 · / 명령
    pg.evaluate("document.querySelector('#ed').innerHTML='<ul class=\"check\"><li>할 일</li></ul><p><br></p>'")
    pg.locator("#ed > p").last.click()
    pg.keyboard.type("/"); pg.wait_for_timeout(100); type_ko(pg, "주의"); pg.wait_for_timeout(100)
    slash = pg.locator("#pick button").count() >= 1
    pg.keyboard.press("Enter"); pg.wait_for_timeout(100); type_ko(pg, "조심")
    check("/ 명령으로 주의 패널", slash and pg.locator("#ed .panel.warn").count() == 1 and "조심" in pg.inner_text("#ed .panel.warn"))
    pg.click("#edSave"); pg.wait_for_timeout(300)

    # 9) 이미지 붙여 넣기(로컬: 작은 이미지)
    pg.goto(URL + f"#/p/{cid}/edit"); pg.wait_for_timeout(200); pg.locator("#ed > p").last.click(); pg.keyboard.press("End"); pg.keyboard.press("Enter")
    png = os.path.join(tempfile.mkdtemp(), "a.png")
    import base64; open(png, "wb").write(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="))
    pg.set_input_files("#edFile", png); pg.wait_for_timeout(900)
    img = pg.locator("#ed figure img").count() == 1
    pg.locator("#ed figure img").click(); pg.wait_for_timeout(100); pg.click('.figbar [data-w="s"]'); pg.wait_for_timeout(50)
    pg.click("#edSave"); pg.wait_for_timeout(300)
    check("이미지 넣기·크기", img and pg.locator("#pDoc figure.w-s img").count() == 1)

    # 10) 보기 화면 체크리스트 누르기 → 저장
    pg.goto(URL + f"#/p/{pid}"); pg.wait_for_timeout(200)
    li = pg.locator("#pDoc ul.check li").first; bb = li.bounding_box()
    pg.mouse.click(bb["x"] + 8, bb["y"] + bb["height"] / 2); pg.wait_for_timeout(300)
    done = pg.evaluate(f"(JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p=>p.id==='{pid}')||{{}}).html.includes('class=\"done\"')")
    check("보기 화면에서 할 일 체크 저장", done)

    # 11) 최근 수정·다크 모드·삭제
    pg.click('[data-nav="recent"]'); pg.wait_for_timeout(200)
    check("최근 수정", pg.locator(".plist a").count() == 2)
    pg.click("#themeBtn"); n_th = pg.locator(".menu.thm [data-th]").count(); pg.click('.menu.thm [data-th="forest"]'); pg.wait_for_timeout(50)
    t1 = pg.evaluate("[document.documentElement.dataset.theme, document.documentElement.dataset.tone, getComputedStyle(document.body).backgroundColor]")
    pg.reload(); pg.wait_for_timeout(300); t2 = pg.evaluate("[document.documentElement.dataset.theme, document.documentElement.dataset.tone]")
    pg.click("#themeBtn"); pg.click('.menu.thm [data-th="paper"]'); t3 = pg.evaluate("document.documentElement.dataset.tone"); pg.click("#themeBtn"); pg.click('.menu.thm [data-th="light"]'); pg.mouse.click(700, 600)
    check("테마 12개 고르기·새로고침해도 유지", n_th == 12 and t1[:2] == ["forest", "dark"] and t1[2] == "rgb(20, 28, 24)" and t2 == ["forest", "dark"] and t3 == "light", f"{n_th},{t1},{t2},{t3}")
    pg.goto(URL + f"#/p/{cid}"); pg.wait_for_timeout(200)
    pg.click("#pMore"); pg.locator(".menu button", has_text="삭제").click(); pg.click("#askOk"); pg.wait_for_timeout(300)
    gone = pg.locator(f'.trow[data-row="{cid}"]').count() == 0
    kept = pg.evaluate(f"!!(JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p=>p.id==='{cid}')||{{}}).trashedAt")
    pg.click('[data-nav="trash"]'); pg.wait_for_timeout(200)
    listed = pg.locator(".trow2", has_text="보스 A").count() == 1 and "7일 뒤 삭제" in pg.inner_text("#main") and pg.inner_text("#nTrash") == "1"
    pg.click(f'[data-tr="{cid}"]'); pg.wait_for_timeout(300)
    back = pg.locator(f'.trow[data-row="{cid}"]').count() == 1 and pg.inner_text("#nTrash") == ""
    check("삭제 → 휴지통 → 되살리기", gone and kept and listed and back, f"{gone},{kept},{listed},{back}")
    pg.goto(URL + f"#/p/{cid}"); pg.wait_for_timeout(200)
    pg.click("#pMore"); pg.locator(".menu button", has_text="삭제").click(); pg.click("#askOk"); pg.wait_for_timeout(200)
    pg.goto(URL + "#/trash"); pg.wait_for_timeout(200); pg.click(f'[data-td="{cid}"]'); pg.click("#askOk"); pg.wait_for_timeout(300)
    check("휴지통에서 영구 삭제", pg.evaluate("JSON.parse(localStorage.getItem('wiki-v1')).pages.length") == 1 and "비어 있어요" in pg.inner_text("#main"))

    # 12) 붙여 넣은 HTML 정리(스크립트 제거)
    clean = pg.evaluate("sanitize('<p onclick=x>a<script>alert(1)</script><img src=x onerror=y><a href=\"javascript:z\">b</a></p>')") if pg.evaluate("typeof sanitize") == "function" else None
    check("HTML 정리", clean is None or ("script" not in clean and "onerror" not in clean and "javascript" not in clean), str(clean))


    # 13) 컨플루언스식 빠른 입력·요소·단축키
    def fresh(title):
        pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.goto(URL + "#/new"); pg.wait_for_timeout(250); pg.fill("#edTitle", title); pg.click("#ed")
    def edh(): return pg.inner_html("#ed")
    def clear_ed(html="<p><br></p>"):
        pg.evaluate("h => { const e = document.querySelector('#ed'); e.innerHTML = h; e.focus(); const r = document.createRange(); r.selectNodeContents(e.querySelector('p') || e); r.collapse(false); getSelection().removeAllRanges(); getSelection().addRange(r); }", html)
    pg.on("dialog", lambda d: d.accept())
    fresh("빠른 입력")
    pg.keyboard.type("# "); r1 = "<h1>" in edh()
    clear_ed(""); pg.keyboard.type("## x"); r_first = "<h2>x</h2>" in edh()
    clear_ed("<p>뒤 글</p>"); pg.keyboard.press("Home"); pg.keyboard.type("### "); r_mid = "<h3>뒤 글</h3>" in edh()
    res = {}
    for tok, want in [("* ", "<ul><li>"), ("- ", "<ul><li>"), ("1. ", "<ol><li>"), ("> ", "<blockquote>"), ("--- ", "<hr>"), ("<> ", 'class="decision"'), ("``` ", "<pre>"), ("[] ", 'class="check"'), ("#### ", "<h4>")]:
        clear_ed(); pg.keyboard.type(tok); res[tok] = want in edh()
    clear_ed(); pg.keyboard.type("## "); pg.keyboard.press("Control+z"); undo = "<h2>" not in edh() and "##" in pg.inner_text("#ed")
    check("줄 맨 앞 빠른 서식 (첫 줄·글 앞에서도)", r1 and r_first and r_mid and all(res.values()) and undo, f"{r1},{r_first},{r_mid},{res},{undo}")
    clear_ed(); pg.keyboard.type("가 **굵게** 나 *기울임* ~~취소~~ `코드` [구글](https://google.com) 끝"); h = edh()
    inl = all(x in h for x in ["<b>굵게</b>", "<i>기울임</i>", "<s>취소</s>", "<code>코드</code>", 'href="https://google.com"'])
    clear_ed(); pg.keyboard.type("공격력*1.5 방어*2"); no_false = "<i>" not in edh()
    check("글 중간 빠른 서식", inl and no_false, h)
    clear_ed(); pg.keyboard.type("마감 //"); pg.wait_for_timeout(100); date = pg.locator("#ed time.date").count() == 1 and pg.locator(".chippop input[type=date]").count() == 1
    pg.keyboard.type("까지"); popclosed = pg.locator(".chippop").count() == 0
    pg.keyboard.type(" :smi"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); emo = "😀" in pg.inner_text("#ed")
    check("// 날짜 · : 이모지", date and popclosed and emo, f"{date},{popclosed},{emo},{edh()}")
    clear_ed(); pg.keyboard.type("/status"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
    pg.keyboard.type("진행 중"); pg.click('.chippop [data-c="blue"]'); pg.keyboard.press("Enter"); pg.wait_for_timeout(50)
    st = pg.locator("#ed span.status.blue", has_text="진행 중").count() == 1
    pg.keyboard.press("End"); pg.keyboard.press("Enter"); pg.keyboard.type("/expand"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.keyboard.type("자세히"); pg.keyboard.press("Enter"); pg.keyboard.type("숨은 내용")
    ex = pg.locator("#ed .expand .xtitle", has_text="자세히").count() == 1 and pg.locator("#ed .expand .xbody", has_text="숨은 내용").count() == 1
    pg.keyboard.press("Enter"); pg.keyboard.press("Enter"); pg.keyboard.type("/toc"); pg.wait_for_timeout(100); pg.keyboard.press("Enter")
    pg.keyboard.type("/2단"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.keyboard.type("왼쪽")
    lay = pg.locator("#ed .cols.c2 .col").count() == 2
    pg.locator("#ed > p").last.click(); pg.keyboard.type("/include"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(100); pg.keyboard.type("전투"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
    inc = pg.locator("#ed div.include").count() == 1
    pg.locator("#ed > p").last.click(); pg.keyboard.type("제목줄"); pg.keyboard.press("Control+Alt+2"); hk = pg.locator("#ed h2", has_text="제목줄").count() == 1
    pg.keyboard.press("Enter"); pg.keyboard.type("목록줄"); pg.keyboard.press("Control+Shift+8"); ul = pg.locator("#ed ul li", has_text="목록줄").count() == 1
    pg.keyboard.press("Enter"); pg.keyboard.press("Enter"); pg.keyboard.type("칠하기"); pg.keyboard.press("Shift+Home"); pg.keyboard.press("Control+Alt+y"); mk = pg.locator("#ed mark", has_text="칠하기").count() == 1
    check("/ 요소 (상태·접기·목차·단·불러오기) · 편집 단축키", st and ex and lay and inc and hk and ul and mk, f"{st},{ex},{lay},{inc},{hk},{ul},{mk}")
    pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(300)
    on_view = pg.locator("#pDoc").count() == 1
    hidden = not pg.locator("#pDoc .expand .xbody").is_visible()
    pg.click("#pDoc .expand .xtitle"); shown = pg.locator("#pDoc .expand .xbody").is_visible()
    toc = pg.locator("#pDoc .toc a[data-to]").count() >= 1
    incv = "조심" in pg.inner_text("#pDoc .include")
    chips = pg.locator("#pDoc span.status.blue").count() == 1 and pg.locator("#pDoc mark").count() == 1 and pg.locator("#pDoc ul li", has_text="목록줄").count() == 1
    check("보기 화면: 접기 열기·목차·불러오기·배지", on_view and hidden and shown and toc and incv and chips, f"{on_view},{hidden},{shown},{toc},{incv},{chips}")
    pg.mouse.click(5, 300); pg.keyboard.press("Shift+Slash"); pg.wait_for_timeout(100); keys = pg.locator(".keys .ours").count() == 1
    pg.keyboard.press("Escape"); pg.keyboard.press("BracketLeft"); side = pg.evaluate("document.body.classList.contains('sidehide')"); pg.keyboard.press("BracketLeft")
    check("? 단축키 창 · [ 왼쪽 메뉴 접기", keys and side, f"{keys},{side}")

    # 14) 편집 중 로고·만들기 누르기 (브라우저 확인창 없이)
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.goto(URL + "#/new"); pg.wait_for_timeout(250)
    pg.fill("#edTitle", "쓰다 만 글"); pg.click("#ed"); pg.keyboard.type("내용")
    pg.click(".logo"); pg.wait_for_timeout(150); asked = pg.locator("#askOk").count() == 1
    pg.click("#askOk"); pg.wait_for_timeout(250); home = pg.locator("#ed").count() == 0 and pg.evaluate("location.hash") in ("#/", "")
    pg.click("#createBtn"); pg.wait_for_timeout(200); pg.fill("#edTitle", "두 번째"); pg.click("#ed"); pg.keyboard.type("글")
    pg.click("#createBtn"); pg.wait_for_timeout(150); asked2 = pg.locator("#askOk").count() == 1; pg.click("#askOk"); pg.wait_for_timeout(250)
    blank = pg.input_value("#edTitle") == "" and pg.locator("#ed").count() == 1
    pg.click(".logo"); pg.wait_for_timeout(250); clean_home = pg.locator("#ed").count() == 0
    check("편집 중 로고·만들기 → 화면 안 창으로 묻고 이동", asked and home and asked2 and blank and clean_home, f"{asked},{home},{asked2},{blank},{clean_home}")

    # 15) 휴지통 7일 지나면 자동 영구 삭제
    pg.evaluate("""() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); const t = Date.now();
      d.pages.push({id:'old1',title:'오래된',html:'',parent:null,order:9,trashedAt:t-8*864e5,trashGroup:'old1'}, {id:'new1',title:'최근 지움',html:'',parent:null,order:10,trashedAt:t-2*864e5,trashGroup:'new1'});
      localStorage.setItem('wiki-v1', JSON.stringify(d)); }""")
    pg.goto(URL + "#/trash"); pg.reload(); pg.wait_for_timeout(400)
    ids = pg.evaluate("JSON.parse(localStorage.getItem('wiki-v1')).pages.map(p=>p.id)")
    check("7일 지난 휴지통 자동 삭제 (2일 된 건 남음)", "old1" not in ids and "new1" in ids and "5일 뒤 삭제" in pg.inner_text("#main"), str(ids))

    # 16) 플로우차트·간트·만들기(하위로)
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(200)
    pg.fill("#edTitle", "전투 흐름"); pg.click("#ed"); pg.keyboard.type("/flowchart"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
    opened = pg.locator("#feCanvas .fc-node").count() == 2   # 시작 + 새 상자
    pg.locator('#feSide [data-f="t"]').fill("공격"); pg.keyboard.press("Tab"); pg.wait_for_timeout(100); pg.locator('#feSide [data-f="t"]').fill("피격")
    pg.locator('#feSide [data-f="note"]').fill("맞으면 경직"); pg.wait_for_timeout(50)
    three = pg.locator("#feCanvas .fc-node").count() == 3
    # 점 끌어서: 피격 → 시작 (뒤로 가는 선)
    pid_n = pg.evaluate("[...document.querySelectorAll('#feCanvas .fc-node')].find(n=>n.textContent.includes('피격')).dataset.id")
    sid_n = pg.evaluate("[...document.querySelectorAll('#feCanvas .fc-node')].find(n=>n.textContent.includes('시작')).dataset.id")
    pg.locator(f'#feCanvas .fc-node[data-id="{pid_n}"]').hover(); port = pg.locator(f'#feCanvas .fc-node[data-id="{pid_n}"] .fc-port').bounding_box(); tgt = pg.locator(f'#feCanvas .fc-node[data-id="{sid_n}"]').bounding_box()
    pg.mouse.move(port["x"] + 6, port["y"] + 6); pg.mouse.down(); pg.mouse.move(tgt["x"] + 40, tgt["y"] + 20, steps=8); pg.mouse.up(); pg.wait_for_timeout(150)
    back_edge = pg.locator("#feCanvas .fc-e.back").count() == 1
    # 글로 한꺼번에
    pg.click('[data-fe="text"]'); ta = pg.locator(".fe-text textarea"); ta.fill(ta.input_value() + "\n공격 -> {가드 중?}\n{가드 중?} -> 패링 : 예\n{가드 중?} -.-> 피격 : 아니오")
    pg.click('.fe-text [data-t="ok"]'); pg.wait_for_timeout(200)
    txt_ok = pg.locator("#feCanvas .fc-node.sh-dec").count() == 1 and pg.locator("#feCanvas .fc-node").count() == 5 and pg.locator("#feCanvas .fc-e.dash").count() == 1 and pg.locator("#feCanvas .fc-el", has_text="예").count() == 1
    note_kept = pg.evaluate("[...document.querySelectorAll('#feCanvas .fc-node')].some(n=>n.textContent.includes('피격') && n.textContent.includes('ⓘ'))")
    pg.click('[data-fe="dir"]'); pg.wait_for_timeout(100); vert = pg.locator('#feCanvas .fc-stage[data-dir="v"]').count() == 1
    pg.keyboard.press("Escape"); pg.wait_for_timeout(50); still = pg.locator("#feCanvas").count() == 1 and pg.locator('.fe-text [data-t="x"]').count() == 1   # Esc → 버릴지 묻기
    pg.click('.fe-text [data-t="x"]')
    pg.click('[data-fe="ok"]'); pg.wait_for_timeout(200)
    check("플로우차트 편집: Tab 이어 만들기·점 끌어 연결·뒤로 가는 선·글로 넣기·세로", opened and three and back_edge and txt_ok and note_kept and vert and still, f"{opened},{three},{back_edge},{txt_ok},{note_kept},{vert},{still}")
    pg.locator("#ed > p").last.click(); pg.keyboard.type("/gantt"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
    rows0 = pg.locator("#geRows tr").count(); pg.click('[data-ge="add"]'); pg.keyboard.type("테스트 일정"); pg.wait_for_timeout(100)
    g_ok = rows0 == 3 and pg.locator("#gePrev .gt-bar", has_text="테스트 일정").count() == 1
    pg.click('[data-ge="ok"]'); pg.wait_for_timeout(200)
    pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(400)
    view_ok = pg.locator("#pDoc .fc-node").count() == 5 and pg.locator("#pDoc .gt-bar").count() >= 3 and pg.locator("#pDoc .gt-ms").count() == 1
    pg.locator("#pDoc .fc-node", has_text="피격").hover(); pg.wait_for_timeout(100); tip = pg.locator("#pDoc .fc-tip", has_text="맞으면 경직").count() == 1
    pg.locator("#pDoc .fc-node", has_text="피격").click(); pg.mouse.move(5, 5); pg.wait_for_timeout(100); pinned = pg.locator("#pDoc .fc-tip", has_text="맞으면 경직").count() == 1
    hi = pg.locator("#pDoc .fc-node.dim").count() >= 1
    pg.mouse.click(5, 300); pg.wait_for_timeout(100); closed = pg.locator("#pDoc .fc-tip").count() == 0
    pg.locator("#pDoc .fc-node", has_text="피격").click(); pg.wait_for_timeout(80); pg.click("#pDoc .fc-tip [data-pin]"); pg.mouse.click(5, 300); pg.wait_for_timeout(100)
    keep = pg.locator("#pDoc .fc-tip.pin").count() == 1; pg.click("#pDoc .fc-tip [data-pin]"); pg.wait_for_timeout(80)
    pinned = pinned and closed and keep and pg.locator("#pDoc .fc-tip").count() == 0
    pg.locator("#pDoc .fc-node", has_text="피격").click(); pg.wait_for_timeout(80)
    hi = pg.locator("#pDoc .fc-node.dim").count() >= 1
    pg.click('#pDoc [data-fb="all"]'); allv = pg.locator("#pDoc .fc-note", has_text="맞으면 경직").count() == 1
    srch = "가드 중" in pg.evaluate("(JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p=>p.title==='전투 흐름')||{}).text || ''")
    check("보기: 차트 그리기·마우스 설명·눌러서 켜 두기·경로 강조·설명 모두 보기·검색", g_ok and view_ok and tip and pinned and hi and allv and srch, f"{g_ok},{view_ok},{tip},{pinned},{hi},{allv},{srch}")
    fid = pg.evaluate("location.hash.split('/')[2]")
    pg.click("#createBtn"); pg.wait_for_timeout(200); pg.fill("#edTitle", "하위 확인"); pg.click("#ed"); pg.keyboard.type("본문"); pg.keyboard.press("Control+s"); pg.wait_for_timeout(300)
    par = pg.evaluate("(JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p=>p.title==='하위 확인')||{}).parent")
    check("페이지 연 상태에서 만들기 → 하위 페이지", par == fid, f"{par},{fid}")

    # 17) 표 정렬
    tbl = "<table><tbody><tr><th>이름</th><th>공격력</th><th>마감</th></tr><tr><td>골렘</td><td>1,200</td><td><time class='date' datetime='2026-12-05'>x</time></td></tr><tr><td>가고일</td><td>80</td><td></td></tr><tr><td>나가</td><td>350</td><td><time class='date' datetime='2026-11-30'>x</time></td></tr><tr><td>몬스터10</td><td></td><td></td></tr><tr><td>몬스터2</td><td>12.5%</td><td></td></tr></tbody></table><ul class='check'><li>체크</li></ul>"
    pg.evaluate("h => { const d = JSON.parse(localStorage.getItem('wiki-v1')); d.pages.push({id:'tb1',title:'표 정렬',html:h,parent:null,order:99,createdAt:1,updatedAt:1,createdBy:{name:'나'},updatedBy:{name:'나'},version:1}); localStorage.setItem('wiki-v1', JSON.stringify(d)); }", tbl)
    pg.goto(URL + "#/p/tb1"); pg.reload(); pg.wait_for_timeout(300)
    col = lambda i: pg.evaluate(f"[...document.querySelectorAll('#pDoc tr')].slice(1).map(r=>r.cells[{i}].textContent.trim())")
    pg.locator("#pDoc th", has_text="이름").click(); a1 = col(0)
    pg.locator("#pDoc th", has_text="공격력").click(); a2 = col(1); pg.locator("#pDoc th", has_text="공격력").click(); a3 = col(1)
    pg.locator("#pDoc th", has_text="공격력").click(); a4 = col(0)
    pg.locator("#pDoc th", has_text="마감").click(); a5 = col(0)
    pg.locator("#pDoc ul.check li").click(position={"x": 5, "y": 8}); pg.wait_for_timeout(300)
    saved = pg.evaluate("(()=>{const d=document.createElement('div');d.innerHTML=JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p=>p.id==='tb1').html;return [...d.querySelectorAll('tr')].slice(1).map(r=>r.cells[0].textContent)})()")
    ok = a1 == ["가고일", "골렘", "나가", "몬스터2", "몬스터10"] and a2[:4] == ["12.5%", "80", "350", "1,200"] and a2[4] == "" and a3[:4] == ["1,200", "350", "80", "12.5%"] and a3[4] == "" \
         and a4 == ["골렘", "가고일", "나가", "몬스터10", "몬스터2"] and a5[:2] == ["나가", "골렘"] and saved == ["골렘", "가고일", "나가", "몬스터10", "몬스터2"]
    check("표 머리 눌러 정렬 (가나다·숫자·날짜·빈칸 맨 뒤·원래대로, 저장엔 안 남음)", ok, f"{a1} {a2} {a3} {a4} {a5} {saved}")
    pg.goto(URL + "#/p/tb1/edit"); pg.wait_for_timeout(300); pg.locator("#ed td", has_text="80").click(); pg.wait_for_timeout(100)
    pg.click('.tblbar [data-t="sd"]'); pg.wait_for_timeout(100)
    e1 = pg.evaluate("[...document.querySelectorAll('#ed tr')].slice(1).map(r=>r.cells[1].textContent.trim())")
    check("편집 중 표 막대 정렬 ↓ (저장되는 정렬)", e1[:4] == ["1,200", "350", "80", "12.5%"] and pg.evaluate("document.querySelector('#ed tr').cells[0].tagName") == "TH", str(e1))

    # 18) 댓글: 서식·멘션·날짜·할 일·편집·답글·반응·링크·알림
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)
    pg.evaluate("""() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); d.pages.push({id:'cm1',title:'댓글 시험',html:'<p>본문</p>',parent:null,order:120,createdAt:1,updatedAt:1,createdBy:{email:'kim@x.com',name:'김기획'},updatedBy:{email:'lee@x.com',name:'이영호'},version:1});
      d.notes = [{id:'nn1',to:'',from:{email:'lee@x.com',name:'이영호'},kind:'mc',pageId:'cm1',cid:'',title:'댓글 시험',text:'봐 주세요',at:Date.now(),read:false}]; localStorage.setItem('wiki-v1', JSON.stringify(d)); }""")
    pg.goto(URL + "#/p/cm1"); pg.reload(); pg.wait_for_timeout(400)
    bell = pg.inner_text("#noteN") == "1"
    pg.click("#cIn"); pg.keyboard.type("검토 **중요** 부탁"); pg.keyboard.press("Enter"); pg.keyboard.type("[] 수치 확인 "); pg.keyboard.type("@김"); pg.wait_for_timeout(100)
    pick = pg.locator("#pick button", has_text="김기획").count() == 1; pg.keyboard.press("Enter"); pg.keyboard.type("//"); pg.wait_for_timeout(100); pg.keyboard.press("Escape")
    pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(400)
    h = pg.inner_html("#cmtList")
    rich = all(x in h for x in ["<b>중요</b>", 'class="check"', 'class="mention"', 'data-email="kim@x.com"', 'class="date'])
    nts = pg.evaluate("JSON.parse(localStorage.getItem('wiki-v1')).notes.filter(n=>n.to==='kim@x.com').map(n=>n.kind)")
    check("댓글 서식·할 일·@멘션·// 날짜 + 멘션 알림(작성자 중복 없음)", bell and pick and rich and nts == ["mc"], f"{bell},{pick},{rich},{nts}")
    cm = pg.locator("#cmtList .cmt").first
    cm.locator("[data-cedit]").click(); pg.wait_for_timeout(100); pg.keyboard.type(" 수정"); pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(300)
    edited = "수정됨" in pg.inner_text("#cmtList") and "수정" in pg.inner_text("#cmtList .ct")
    pg.locator("#cmtList .cmt").first.locator("[data-crep]").click(); pg.keyboard.type("답 달아요"); pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(300)
    reply = pg.locator("#cmtList .cmt.rep", has_text="답 달아요").count() == 1
    pg.locator("#cmtList .cmt").first.locator("[data-cre]").first.click(); pg.click('.menu.reacts [data-pick="👍"]'); pg.wait_for_timeout(300)
    react = pg.locator("#cmtList .rc", has_text="👍 1").count() == 1
    li = pg.locator("#cmtList .ct ul.check li").first; li.click(position={"x": 6, "y": 8}); pg.wait_for_timeout(300)
    done = 'class="done"' in pg.evaluate("JSON.parse(localStorage.getItem('wiki-v1')).comments.find(c=>c.pageId==='cm1' && !c.parent).html")
    cid = pg.evaluate("JSON.parse(localStorage.getItem('wiki-v1')).comments.find(c=>c.pageId==='cm1' && !c.parent).id")
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.goto(URL + f"#/p/cm1/c/{cid}"); pg.wait_for_timeout(400); flash = pg.locator(f"#c-{cid}.flash").count() == 1
    check("댓글 편집·답글·반응·할 일 체크 저장·댓글 링크", edited and reply and react and done and flash, f"{edited},{reply},{react},{done},{flash}")
    pg.click("#noteBtn"); pg.wait_for_timeout(100); pg.locator(".menu.notes [data-nid]").first.click(); pg.wait_for_timeout(300)
    readok = pg.inner_text("#noteN") == "" and pg.evaluate("location.hash") == "#/p/cm1"
    pg.goto(URL + "#/p/cm1/edit"); pg.wait_for_timeout(300); pg.locator("#ed p").last.click(); pg.keyboard.press("End"); pg.keyboard.type(" @이영"); pg.wait_for_timeout(100); pg.keyboard.press("Enter")
    pg.keyboard.press("Control+s"); pg.wait_for_timeout(400)
    mp = pg.evaluate("JSON.parse(localStorage.getItem('wiki-v1')).notes.filter(n=>n.to==='lee@x.com').map(n=>n.kind)")
    check("알림 종: 눌러서 이동·읽음 / 페이지 본문 @멘션 알림", readok and mp == ["mp"] and pg.locator("#pDoc span.mention").count() == 1, f"{readok},{mp}")

    # 19) 본문 너비·왼쪽 메뉴 너비
    pg.goto(URL + "#/p/cm1"); pg.wait_for_timeout(300)
    w0 = pg.evaluate("document.querySelector('#pDoc').getBoundingClientRect().width")
    pg.click("[data-wbtn]"); pg.wait_for_timeout(100); w1 = pg.evaluate("document.querySelector('#pDoc').getBoundingClientRect().width")
    pg.click("[data-wbtn]"); pg.wait_for_timeout(100); lblx = pg.inner_text("[data-wbtn]")
    pg.click("[data-wbtn]"); pg.wait_for_timeout(100); w2 = pg.evaluate("document.querySelector('#pDoc').getBoundingClientRect().width"); lbl = pg.inner_text("[data-wbtn]")
    pg.goto(URL + "#/p/cm1/edit"); pg.wait_for_timeout(300); we = pg.evaluate("document.querySelector('#ed').getBoundingClientRect().width"); pg.click("#edCancel"); pg.wait_for_timeout(200)
    pg.click("[data-wbtn]"); pg.wait_for_timeout(100)
    bb = pg.locator(".side-rz").bounding_box(); pg.mouse.move(bb["x"] + 4, bb["y"] + 200); pg.mouse.down(); pg.mouse.move(420, 300, steps=6); pg.mouse.up(); pg.wait_for_timeout(100)
    sw = pg.evaluate("document.querySelector('.side').getBoundingClientRect().width"); pg.reload(); pg.wait_for_timeout(300); sw2 = pg.evaluate("document.querySelector('.side').getBoundingClientRect().width")
    pg.dblclick(".side-rz"); sw3 = pg.evaluate("document.querySelector('.side').getBoundingClientRect().width")
    check("본문 너비 보통→넓게→전체(편집도 같이)·왼쪽 메뉴 끌어서 넓히기", w1 > w0 and w2 >= w1 and "더 넓게" in lblx and "전체" in lbl and abs(we - w2) < 80 and 400 <= sw <= 440 and abs(sw2 - sw) < 2 and sw3 == 280, f"{w0},{w1},{w2},{lbl},{we},{sw},{sw2},{sw3}")

    # 20) 줄 중간 [] → 할 일, 할 일 속 날짜 지나면 빨강
    pg.goto(URL + "#/p/cm1"); pg.wait_for_timeout(300)
    pg.click("#cIn"); pg.keyboard.type("@김"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.keyboard.type("테스트 [] ")
    mid = pg.locator("#cIn ul.check li span.mention").count() == 1 and "[]" not in pg.inner_text("#cIn") and "테스트" in pg.inner_text("#cIn ul.check li")
    pg.keyboard.type("//"); pg.wait_for_timeout(100); today = pg.locator("#cIn ul.check li time.date.today").count() == 1
    pg.fill(".chippop input[type=date]", "2020-01-01"); pg.wait_for_timeout(50); late_ed = pg.locator("#cIn time.date.late").count() == 1
    pg.keyboard.press("Escape"); pg.click("#cIn"); pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(400)
    late_v = pg.locator("#cmtList .ct time.date.late").count() >= 1
    pg.locator("#cmtList .ct ul.check li", has_text="테스트").first.click(position={"x": 6, "y": 8}); pg.wait_for_timeout(300)
    done_v = pg.locator("#cmtList .ct time.date.doneD").count() >= 1
    pg.goto(URL + "#/p/cm1/edit"); pg.wait_for_timeout(300); pg.locator("#ed p").last.click(); pg.keyboard.press("End"); pg.keyboard.press("Enter")
    pg.keyboard.type("보스 패턴 정리 [] 마감 "); pg.keyboard.type("//"); pg.wait_for_timeout(100); pg.fill(".chippop input[type=date]", "2020-01-01"); pg.keyboard.press("Escape")
    pg.click("#ed"); pg.keyboard.press("Control+s"); pg.wait_for_timeout(400)
    page_late = pg.locator("#pDoc ul.check li", has_text="보스 패턴 정리").locator("time.date.late").count() == 1
    check("줄 중간 [] → 할 일(멘션 유지) · 할 일 날짜 오늘=노랑·지남=빨강·끝냄=회색 (댓글·글)", mid and today and late_ed and late_v and done_v and page_late, f"{mid},{today},{late_ed},{late_v},{done_v},{page_late}")

    # 21) 한글 입력 중에도 @멘션·/ 메뉴 검색 (입력기 흉내)
    pg.evaluate("() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); d.pages.push({id:'pp1',title:'사람',html:'',parent:null,order:130,createdAt:1,updatedAt:1,createdBy:{email:'lee@x.com',name:'이영호'},updatedBy:{email:'lee@x.com',name:'이영호'},version:1}); localStorage.setItem('wiki-v1', JSON.stringify(d)); }")
    pg.goto(URL + "#/p/cm1"); pg.reload(); pg.wait_for_timeout(300)
    cdp = pg.context.new_cdp_session(pg); names = lambda: [x.split("\n")[0].strip() for x in pg.locator("#pick button").all_inner_texts()]
    pg.click("#cIn"); pg.keyboard.type("@"); pg.wait_for_timeout(60); ok_steps = []
    for comp in ["ㅇ", "이", "이여", "이영"]:
        cdp.send("Input.imeSetComposition", {"text": comp, "selectionStart": len(comp), "selectionEnd": len(comp)}); pg.wait_for_timeout(60); ok_steps.append(names()[:1] == ["이영호"] or names())
    cdp.send("Input.insertText", {"text": "이영"}); pg.wait_for_timeout(60); pg.keyboard.press("Enter")
    picked = pg.locator("#cIn span.mention", has_text="이영호").count() == 1
    pg.keyboard.type(" @"); cdp.send("Input.insertText", {"text": "ㄱㄱㅎ"}); pg.wait_for_timeout(60); cho = names() == ["김기획"]; pg.keyboard.press("Escape")
    pg.goto(URL + "#/p/cm1/edit"); pg.wait_for_timeout(300); pg.locator("#ed p").last.click(); pg.keyboard.press("End"); pg.keyboard.press("Enter"); pg.keyboard.type("/")
    cdp.send("Input.imeSetComposition", {"text": "ㅈ", "selectionStart": 1, "selectionEnd": 1}); pg.wait_for_timeout(60); sl = "접기" in names()
    cdp.send("Input.imeSetComposition", {"text": "저", "selectionStart": 1, "selectionEnd": 1}); pg.wait_for_timeout(60); sl2 = "접기" in names(); pg.keyboard.press("Escape")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)
    check("한글 입력 중 검색: @ㅇ·@이여 → 이영호, @ㄱㄱㅎ(초성) → 김기획, /ㅈ·/저 → 접기", all(x is True for x in ok_steps) and picked and cho and sl and sl2, f"{ok_steps},{picked},{cho},{sl},{sl2}")

    # 22) 도구 막대 '+ 더 넣기' 메뉴 → 플로우차트
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "더 넣기 확인"); pg.click("#ed")
    pg.click('[data-act="more"]'); pg.wait_for_timeout(150); menu_ok = pg.locator(".menu button", has_text="플로우차트").count() == 1
    pg.locator(".menu button", has_text="플로우차트").click(); pg.wait_for_timeout(300); fe = pg.locator("#feCanvas").count() == 1
    pg.click('[data-fe="ok"]'); pg.wait_for_timeout(200)
    check("'+ 더 넣기' 메뉴가 열리고 플로우차트 넣기", menu_ok and fe and pg.locator("#ed div.flow").count() == 1, f"{menu_ok},{fe}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 23) 모든 넣기·서식 동작: 눌러서 반응하는지 + Ctrl+Z(또는 Alt+Z)로 되돌리고 Ctrl+Y로 다시
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "되돌리기 확인")
    def setup(sel_all=False):
        pg.evaluate("""s => { const e = document.querySelector('#ed'); e.__u = null; e.innerHTML = '<p>가나다</p>'; e.focus(); const r = document.createRange();
          if (s) r.selectNodeContents(e.querySelector('p')); else { r.selectNodeContents(e.querySelector('p')); r.collapse(false); } getSelection().removeAllRanges(); getSelection().addRange(r); }""", sel_all)
        pg.wait_for_timeout(30)
    edh = lambda: pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    base = "<p>가나다</p>"; bad = []
    def try_act(name, fn, sel_all=False, undo="Control+z"):
        setup(sel_all); fn(); pg.wait_for_timeout(120)
        if pg.locator("#feCanvas").count(): pg.click('[data-fe="ok"]'); pg.wait_for_timeout(150)
        if pg.locator("#gePrev").count(): pg.click('[data-ge="ok"]'); pg.wait_for_timeout(150)
        if pg.locator("#opPrev").count(): pg.click('[data-oe="ok"]'); pg.wait_for_timeout(150)
        if pg.locator(".chippop").count(): pg.keyboard.press("Escape"); pg.wait_for_timeout(50)
        after = edh()
        if after == base: bad.append(name + ":반응없음"); return
        pg.click("#ed", position={"x": 5, "y": 5}) if False else None
        pg.evaluate("document.querySelector('#ed').focus()"); pg.keyboard.press(undo); pg.wait_for_timeout(80)
        if edh() != base and not (name.startswith("슬래시") and edh().replace("&nbsp;", " ") == "<p>가나다 </p>"): bad.append(name + ":되돌리기안됨 " + edh()[:80]); return
        pg.keyboard.press("Control+y"); pg.wait_for_timeout(80)
        if edh() != after: bad.append(name + ":다시하기안됨")
    tb = lambda sel: (lambda: pg.click(f'#edbar {sel}'))
    for k in ["bold", "italic", "underline", "strikeThrough"]: try_act(k, tb(f'[data-cmd="{k}"]'), True)
    try_act("code(인라인)", tb('[data-act="code"]'), True)
    for k in ["insertUnorderedList", "insertOrderedList"]: try_act(k, tb(f'[data-cmd="{k}"]'))
    for k in ["check", "quote", "pre", "hr", "table"]: try_act(k, tb(f'[data-act="{k}"]'))
    for lbl in ["정보", "메모", "성공", "주의", "오류"]:
        try_act("패널 " + lbl, lambda lbl=lbl: (pg.click('#edbar [data-act="panel"]'), pg.wait_for_timeout(80), pg.locator(".menu button", has_text=lbl).click()))
    for lbl in ["접기", "상태", "날짜", "결정", "목차", "2단 레이아웃", "3단 레이아웃", "플로우차트", "간트 차트", "옵션 패널", "나란히 놓기"]:
        try_act("더 넣기 " + lbl, lambda lbl=lbl: (pg.click('#edbar [data-act="more"]'), pg.wait_for_timeout(80), pg.locator(".menu button", has_text=lbl).first.click()))
    try_act("글 모양 제목2", lambda: pg.select_option("#edbar select", "h2"))
    for cmd in ["/code", "/divider", "/panel", "/table", "/expand", "/quote", "/action", "/decision", "/toc", "/layout", "/heading", "/options", "/side"]:
        try_act("슬래시 " + cmd, lambda cmd=cmd: (pg.keyboard.type(" " + cmd), pg.wait_for_timeout(80), pg.keyboard.press("Enter")))
    for keys, sa in [("Control+Alt+1", False), ("Control+Shift+8", False), ("Control+Shift+7", False), ("Control+Shift+9", False), ("Control+Alt+e", False), ("Control+Alt+y", True), ("Control+Shift+s", True), ("Control+b", True)]:
        try_act("단축키 " + keys, lambda keys=keys: pg.keyboard.press(keys), sa)
    for typed in ["--- ", "``` ", "## ", "> ", "[] "]:
        def f(typed=typed): pg.evaluate("(() => { const e = document.querySelector('#ed'); const p = document.createElement('p'); p.innerHTML = '<br>'; e.appendChild(p); const r = document.createRange(); r.setStart(p, 0); getSelection().removeAllRanges(); getSelection().addRange(r); })()"); pg.keyboard.type(typed)
        setup(); f(); after = edh(); pg.keyboard.press("Alt+z"); pg.wait_for_timeout(60); txt = pg.inner_text("#ed")
        if typed.strip() not in txt: bad.append("빠른서식 " + typed + ":Alt+Z 안됨")
    setup(); pg.keyboard.type(" 새로 친 글"); pg.wait_for_timeout(900); pg.keyboard.type(" 두번째"); pg.keyboard.press("Control+z"); pg.wait_for_timeout(60)
    t1 = pg.inner_text("#ed"); pg.keyboard.press("Control+z"); t2 = pg.inner_text("#ed")
    if not ("새로 친 글" in t1 and "두번째" not in t1 and t2.strip() == "가나다"): bad.append(f"글자 되돌리기: {t1!r} {t2!r}")
    check("모든 넣기·서식 동작 반응 + Ctrl+Z/Alt+Z 되돌리기 + Ctrl+Y 다시 하기", not bad, " / ".join(bad))
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 24) 목록 Tab·Shift+Tab·Backspace·Enter, 보통 줄 들여쓰기, 표 Tab 이동
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "목록 키"); pg.click("#ed")
    def put(html, sel, off=0):
        pg.evaluate("([h,q,o]) => { const e = document.querySelector('#ed'); e.__u = null; e.innerHTML = h; e.focus(); const t = e.querySelector(q); const n = t.firstChild && t.firstChild.nodeType === 3 ? t.firstChild : t; const r = document.createRange(); r.setStart(n, o); getSelection().removeAllRanges(); getSelection().addRange(r); }", [html, sel, off])
    edh = lambda: pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)").replace("&nbsp;", " ")
    res = {}
    for tag in ["ol", "ul"]:
        put(f"<{tag}><li>Counter</li><li>둘</li><li>셋</li></{tag}>", "li:nth-child(2)"); pg.keyboard.press("Tab"); a = edh()
        res[tag + " Tab"] = a == f"<{tag}><li>Counter<{tag}><li>둘</li></{tag}></li><li>셋</li></{tag}>"
        pg.keyboard.press("Shift+Tab"); res[tag + " Shift+Tab"] = edh() == f"<{tag}><li>Counter</li><li>둘</li><li>셋</li></{tag}>"
        pg.keyboard.press("Shift+Tab"); res[tag + " Shift+Tab 맨바깥→글"] = edh() == f"<{tag}><li>Counter</li></{tag}><p>둘</p><{tag}><li>셋</li></{tag}>"
        put(f"<{tag}><li>Counter</li><li><br></li></{tag}>", "li:first-child", 0); pg.keyboard.press("Backspace"); res[tag + " 첫 항목 Backspace"] = edh() in (f'<p class="in-1">Counter</p><{tag}><li></li></{tag}>', f'<p class="in-1">Counter</p><{tag}><li><br></li></{tag}>')
        put(f"<{tag}><li>a<{tag}><li><br></li></{tag}></li></{tag}>", "li li", 0); pg.keyboard.press("Enter"); res[tag + " 빈 하위 Enter"] = edh().startswith(f"<{tag}><li>a</li><li>")
    put("<ul><li><b>CounterClockWise</b></li><li><b>타입</b></li><li><br></li><li><b>boolean</b></li></ul>", "li:nth-child(3)", 0); pg.keyboard.press("Shift+Tab"); pg.keyboard.type("!")
    res["가운데 빈 항목 Shift+Tab → 그 자리 보통 줄"] = edh() == "<ul><li><b>CounterClockWise</b></li><li><b>타입</b></li></ul><p>!</p><ul><li><b>boolean</b></li></ul>"
    put("<ul><li><b>CounterClockWise</b></li><li><b>타입</b></li><li><br></li><li><b>boolean</b></li></ul>", "li:nth-child(3)", 0); pg.keyboard.press("Backspace"); pg.keyboard.type("그냥 글"); b1 = edh()
    pg.keyboard.press("Home"); pg.keyboard.press("Backspace"); b2 = edh(); pg.keyboard.press("Backspace"); b3 = edh()
    res["가운데 빈 항목 Backspace → 글머리만 없어지고 그 자리에서 글쓰기"] = b1 == '<ul><li><b>CounterClockWise</b></li><li><b>타입</b></li></ul><p class="in-1">그냥 글</p><ul><li><b>boolean</b></li></ul>' and '<p>그냥 글</p>' in b2 and "타입그냥 글" in b3.replace("</b>", "")
    put("<ul><li>타입<ul><li>boolean</li></ul></li><li>기본값</li></ul>", "li li", 0); pg.keyboard.press("Backspace")
    res["하위 항목 맨 앞 Backspace → 한 칸 바깥"] = edh() == "<ul><li>타입</li><li>boolean</li><li>기본값</li></ul>"
    put("<p>들여쓰기</p>", "p", 0); pg.keyboard.press("Tab"); pg.keyboard.press("Tab"); r1 = edh(); pg.keyboard.press("Shift+Tab"); r2 = edh(); pg.keyboard.press("Control+z"); r3 = edh()
    res["보통 줄 Tab/Shift+Tab/되돌리기"] = r1 == '<p class="in-2">들여쓰기</p>' and r2 == '<p class="in-1">들여쓰기</p>' and r3 == '<p class="in-2">들여쓰기</p>'
    put("<table><tbody><tr><th>a</th><th>b</th></tr><tr><td>c</td><td>d</td></tr></tbody></table>", "th", 0); pg.keyboard.press("Tab"); pg.keyboard.type("X")
    pg.keyboard.press("Tab"); pg.keyboard.press("Tab"); pg.keyboard.press("Tab"); pg.keyboard.type("Y"); t = edh()
    res["표 Tab 이동·끝에서 줄 추가"] = "<th>X</th>" in t and t.count("<tr>") == 3 and "<td>Y</td>" in t
    gap = pg.evaluate("""() => { const e = document.querySelector('#ed'); e.innerHTML = '<ul><li>타입<ul><li>boolean</li></ul></li><li>기본값</li></ul>'; const a = e.querySelector('li li').getBoundingClientRect(), b = e.querySelectorAll(':scope>ul>li')[1].getBoundingClientRect(); return b.top - a.bottom; }""")
    res["하위 목록 뒤 간격 없음"] = gap < 8
    check("목록 Tab 들여쓰기·Shift+Tab 내어쓰기·첫 항목 Backspace·빈 항목 Enter·보통 줄·표", all(res.values()), str({k: v for k, v in res.items() if not v}))
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 25) 오른쪽 위 바로가기 링크
    pg.goto(URL + "#/p/cm1"); pg.wait_for_timeout(300)
    pg.click("#pFav"); pg.wait_for_timeout(200)
    pg.goto(URL + "#/"); pg.wait_for_timeout(200); has = pg.locator("#qlinks .qlink", has_text="댓글 시험").count() == 1
    pg.click("#qlinks .qlink"); pg.wait_for_timeout(300); went = pg.evaluate("location.hash") == "#/p/cm1" and pg.locator("#qlinks .qlink.on").count() == 1
    pg.reload(); pg.wait_for_timeout(300); kept = pg.locator("#qlinks .qlink").count() == 1
    pg.click("#qlinks .qlink", button="right"); pg.locator(".menu button", has_text="즐겨찾기에서 빼기").click(); pg.wait_for_timeout(200)
    gone = pg.locator("#qlinks .qlink").count() == 0
    check("오른쪽 위 바로가기: 페이지 메뉴로 넣기·눌러서 이동·새로고침해도 유지·우클릭으로 빼기", has and went and kept and gone, f"{has},{went},{kept},{gone}")

    # 26) 옵션 패널·나란히 놓기·글 사이 이미지
    import os, base64, tempfile
    png = os.path.join(tempfile.gettempdir(), "wiki_t.png")
    open(png, "wb").write(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAFklEQVR4nGP8z0AaYBzVMKphVAN9NQAAjd8B/1m7l3kAAAAASUVORK5CYII="))
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "옵션 시험"); pg.click("#ed")
    pg.keyboard.type("/options"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
    dflt = pg.locator("#opRows tr").count() == 1 and pg.locator("#opTitle").input_value() == "" and pg.locator('#opRows [data-f="n"]').first.input_value() == ""
    last = pg.locator('#opRows [data-f="n"]').last
    last.evaluate("(el, t) => { const dt = new DataTransfer(); dt.setData('text/plain', t); el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }", "DoNotLookAtTarget\tfalse\t대상을 보지 않음\nMoveSpeedRate\t1.5\nENUM_MoveSpeed\tWalk")
    pg.wait_for_timeout(100)
    pasted = pg.locator("#opRows tr").count() == 3 and pg.locator("#opPrev .ock").count() == 1 and pg.locator("#opPrev .oin.sel", has_text="Walk").count() == 1 and pg.locator("#opPrev .oin.num", has_text="1.5").count() == 1
    pg.click('[data-oe="ok"]'); pg.wait_for_timeout(200); in_ed = pg.locator("#ed div.opts .opv").count() == 1
    # 나란히: 왼쪽 이미지, 오른쪽 옵션 패널
    pg.locator("#ed > p").last.click(); pg.keyboard.type("/side"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
    pg.set_input_files("#edFile", png); pg.wait_for_timeout(400)
    img_in_col = pg.locator("#ed .cols.fit .col").first.locator("figure img").count() == 1
    pg.locator("#ed .cols.fit .col").nth(1).locator("p").click(); pg.keyboard.type("/options"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(200); pg.click('[data-oe="ok"]'); pg.wait_for_timeout(200)
    opt_in_col = pg.locator("#ed .cols.fit .col").nth(1).locator("div.opts").count() == 1
    # 글 사이 이미지 두 장 나란히
    pg.evaluate("(() => { const e = document.querySelector('#ed'); const p = document.createElement('p'); p.textContent = '공격 패턴 예시 '; e.appendChild(p); const r = document.createRange(); r.setStart(p.firstChild, 8); getSelection().removeAllRanges(); getSelection().addRange(r); saveSel(); })()")
    pg.set_input_files("#edFile", png); pg.wait_for_timeout(400); pg.set_input_files("#edFile", png); pg.wait_for_timeout(400)
    two_inline = pg.evaluate("[...document.querySelectorAll('#ed p')].some(p => p.querySelectorAll('span.ifig img').length === 2 && p.textContent.includes('공격 패턴'))")
    pg.locator("#ed span.ifig img").first.click(); pg.wait_for_timeout(100); pg.locator(".figbar button", has_text="한 줄 차지").click(); pg.wait_for_timeout(100)
    tog = pg.locator("#ed span.ifig").count() == 1
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(100); undo_ok = pg.locator("#ed span.ifig").count() == 2
    pg.evaluate("document.querySelector('#ed').focus()"); pg.keyboard.press("Control+s"); pg.wait_for_timeout(400)
    view = pg.locator("#pDoc .cols.fit figure img").count() == 1 and pg.locator("#pDoc .cols.fit .opv").count() == 1 and pg.locator("#pDoc p span.ifig img").count() == 2 and pg.locator("#pDoc .opv").count() == 2
    pg.locator("#pDoc .opv-t tr.hasd").first.hover(); pg.wait_for_timeout(50); tip = pg.locator("#optTip", has_text="대상을 보지 않음").is_visible() and not pg.locator("#pDoc .opv-t tr.od").first.is_visible()
    srch = "DoNotLookAtTarget" in pg.evaluate("(JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p=>p.title==='옵션 시험')||{}).text || ''")
    check("옵션 패널(기본·엑셀 붙여넣기·설명)·나란히(이미지|패널)·글 사이 이미지 2장·한 줄 전환·되돌리기·검색", dflt and pasted and in_ed and img_in_col and opt_in_col and two_inline and tog and undo_ok and view and tip and srch,
          f"{dflt},{pasted},{in_ed},{img_in_col},{opt_in_col},{two_inline},{tog},{undo_ok},{view},{tip},{srch}")

    # 27) 연결 보기
    pg.evaluate("""() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); const L = (i,t) => `<a class="plink" data-page="${i}" href="#/p/${i}">${t}</a>`;
      const P = (id,title,html,parent,links) => ({id,title,html,text:'',parent:parent||null,order:200,links:links||[],createdAt:1,updatedAt:1,version:1});
      d.pages.push(P('lm_cw','MoveClockWise',`<p>${L('lm_tg','타겟')} ${L('lm_sp','이동 속도')} ${L('lm_bt','BT Task')}</p>`,null,['lm_tg','lm_sp','lm_bt']), P('lm_tg','타겟','<p>대상</p>'), P('lm_sp','이동 속도','<p>속도</p>'), P('lm_bt','BT Task','<p>태스크</p>'),
        P('lm_boss','보스 B',`<p>${L('lm_cw','MoveClockWise')}</p>`,null,['lm_cw']), P('lm_child','하위 메모','<p>x</p>','lm_cw'));
      localStorage.setItem('wiki-v1', JSON.stringify(d)); }""")
    pg.goto(URL + "#/p/lm_cw"); pg.reload(); pg.wait_for_timeout(300); pg.click("#pMap"); pg.wait_for_timeout(300)
    names = lambda: sorted(x.split("\n")[0].strip() for x in pg.locator("#lmBox .fc-node .fc-t").all_inner_texts())
    n1 = names(); lanes = [x.strip() for x in pg.locator("#lmBox .fc-band").all_inner_texts()]
    ok1 = all(any(k in n for n in n1) for k in ["MoveClockWise", "타겟", "이동 속도", "BT Task", "보스 B", "하위 메모"]) and len(lanes) == 3
    pg.uncheck("#lmFam"); pg.wait_for_timeout(200); nofam = not any("하위 메모" in n for n in names())
    pg.locator('#lmBox .fc-node[data-id="plm_bt"]').dblclick(); pg.wait_for_timeout(300)
    went = pg.evaluate("location.hash") == "#/p/lm_bt" and pg.locator("#scrim .modal").count() == 0
    check("🕸 연결 보기: 링크해 온 곳|이 페이지|링크한 곳·위/하위 끄기·두 번 눌러 이동", ok1 and nofam and went, f"{n1},{lanes},{nofam},{went}")

    # 28) 표 칸에 이미지 + 모서리 끌어서 크기 바꾸기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "표 이미지"); pg.click("#ed")
    pg.click('#edbar [data-act="table"]'); pg.wait_for_timeout(100); pg.locator("#ed td").first.click(); pg.set_input_files("#edFile", png); pg.wait_for_timeout(400)
    in_td = pg.locator("#ed td img").count() == 1
    pg.locator("#ed td img").click(); pg.wait_for_timeout(150); bars = pg.locator(".figbar").count() == 1 and pg.locator(".figrz").count() == 1
    w0 = pg.evaluate("document.querySelector('#ed td img').getBoundingClientRect().width"); bb = pg.locator(".figrz").bounding_box()
    pg.mouse.move(bb["x"] + 7, bb["y"] + 7); pg.mouse.down(); pg.mouse.move(bb["x"] + 80, bb["y"] + 7, steps=5); pg.mouse.up(); pg.wait_for_timeout(100)
    w1 = pg.evaluate("document.querySelector('#ed td img').getBoundingClientRect().width")
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(80); wu = pg.evaluate("document.querySelector('#ed td img').getBoundingClientRect().width"); pg.keyboard.press("Control+y"); pg.wait_for_timeout(80)
    pg.evaluate("document.querySelector('#ed').focus()"); pg.keyboard.press("Control+s"); pg.wait_for_timeout(400)
    wv = pg.evaluate("document.querySelector('#pDoc td img').getBoundingClientRect().width")
    check("표 칸에 이미지·그림 막대·모서리 끌어 크기·되돌리기·저장 후 유지", in_td and bars and w1 > w0 + 40 and abs(wu - w0) < 2 and abs(wv - w1) < 2, f"{in_td},{bars},{w0},{w1},{wu},{wv}")

    # 29) 웹에서 끌어온 이미지(맨 img)·행간
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "행간 시험"); pg.click("#ed")
    big = "data:image/png;base64," + base64.b64encode(open(png, "rb").read()).decode()
    pg.evaluate("src => { const e = document.querySelector('#ed'); e.innerHTML = '<table><tbody><tr><th>a</th><th>b</th></tr><tr><td></td><td>x</td></tr></tbody></table><p>끝</p>'; const img = document.createElement('img'); img.src = src; img.width = 3000; e.querySelector('td').appendChild(img); }", big)
    pg.locator("#ed td img").click(); pg.wait_for_timeout(150)
    stray = pg.locator("#ed td span.ifig img").count() == 1 and pg.locator(".figbar").count() == 1
    fits = pg.evaluate("(() => { const i = document.querySelector('#ed td img').getBoundingClientRect(), c = document.querySelector('#ed td').getBoundingClientRect(); return i.right <= c.right + 1; })()")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>첫 줄</p><p>둘째 줄</p><ul><li>목록</li></ul>'; const r = document.createRange(); r.setStart(e.querySelector('p').firstChild, 0); r.setEnd(e.querySelector('li').firstChild, 1); getSelection().removeAllRanges(); getSelection().addRange(r); saveSel(); })()")
    pg.select_option("#lhSel", "lh-3"); pg.wait_for_timeout(80)
    lh = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(80); lhu = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    check("웹에서 끌어온 맨 이미지도 칸 안에·편집 막대 / 행간 넓게(여러 줄·목록)·되돌리기",
          stray and fits and lh == '<p class="lh-3">첫 줄</p><p class="lh-3">둘째 줄</p><ul><li class="lh-3">목록</li></ul>' and "lh-" not in lhu, f"{stray},{fits},{lh},{lhu}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 30) 옵션 패널을 끌어서 표 칸에 넣기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "끌기 시험"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); const d = JSON.stringify({ title: 'MoveClockWise', rows: [{ n: 'TimeOut', t: 'num', v: '1000' }] }).replace(/\"/g, '&quot;'); e.innerHTML = sanitize('<table><tbody><tr><th>이름</th><th>예시</th></tr><tr><td>회전</td><td><br></td></tr></tbody></table><div class=\"opts\" data-opts=\"' + d + '\"></div><p>끝</p>'); prepEditor(e); })()")
    pg.wait_for_timeout(150); pg.hover("#ed div.opts"); h = pg.locator("#ed div.opts [data-bdrag]").bounding_box(); c = pg.locator("#ed td").nth(1).bounding_box()
    pg.mouse.move(h["x"] + 5, h["y"] + 5); pg.mouse.down(); pg.mouse.move(c["x"] + 20, c["y"] + 10, steps=6); pg.mouse.up(); pg.wait_for_timeout(150)
    inCell = pg.locator("#ed td div.opts").count() == 1 and pg.locator(".modal").count() == 0
    saved = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(100); back = pg.locator("#ed td div.opts").count() == 0
    check("옵션 패널을 끌어서 표 칸에 넣기·저장·되돌리기", inCell and '<td><div class="opts"' in saved and back, f"{inCell},{back},{saved[:300]}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 31) 빈 정보 패널 지우기 / 맨 앞 Backspace로 패널 풀기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "패널 지우기"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>위</p><div class=\"panel info\"><p><br></p></div><div class=\"panel note\"><p>글</p></div><p>끝</p>'; caretIn(e.querySelector('.panel p')); })()")
    pg.keyboard.press("Backspace"); pg.wait_for_timeout(80)
    one = pg.locator("#ed div.panel").count() == 1
    pg.evaluate("(() => { const p = document.querySelector('#ed .panel p'); const r = document.createRange(); r.setStart(p.firstChild, 0); getSelection().removeAllRanges(); getSelection().addRange(r); })()")
    pg.keyboard.press("Backspace"); pg.wait_for_timeout(80)
    html = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    check("빈 패널 Backspace로 지우기 / 맨 앞 Backspace는 패널만 풀기", one and "panel" not in html and "<p>글</p>" in html, f"{one},{html}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 32) --- 치고 Enter → 구분선
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "구분선"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>위</p><p><br></p>'; caretIn(e.querySelectorAll('p')[1]); })()")
    pg.keyboard.type("---"); pg.keyboard.press("Enter"); pg.wait_for_timeout(80); pg.keyboard.type("아래")
    html = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    check("--- 치고 Enter → 구분선", html == "<p>위</p><hr><p>아래</p>", html)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 33) 표 바로 위 빈 틈에 커서 → 패널·결정 넣기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "틈"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>위</p><table><tbody><tr><td>a</td></tr></tbody></table><p>끝</p>'; const r = document.createRange(); r.setStart(e, 1); getSelection().removeAllRanges(); getSelection().addRange(r); saveSel(); })()")
    pg.evaluate("insertBlock((() => { const u = document.createElement('ul'); u.className = 'decision'; u.innerHTML = '<li><br></li>'; return u; })(), null)")
    html = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    check("표 바로 위 빈 틈에서도 블록이 그 자리에", html.startswith('<p>위</p><ul class="decision">') and html.index("decision") < html.index("<table"), html)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 34) 표 칸 경계 끌어서 너비 바꾸기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "칸 너비"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<table><tbody><tr><td>a</td><td>b</td></tr><tr><td>c</td><td>d</td></tr></tbody></table><p>끝</p>'; })()")
    c0 = pg.locator("#ed td").first.bounding_box(); x = c0["x"] + c0["width"]; y = c0["y"] + c0["height"] / 2
    pg.mouse.move(x - 1, y); pg.mouse.down(); pg.mouse.move(x - 150, y, steps=5); pg.mouse.up(); pg.wait_for_timeout(80)
    c1 = pg.locator("#ed td").first.bounding_box()
    html = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(80); c2 = pg.locator("#ed td").first.bounding_box()
    check("표 칸 경계 끌어서 너비 바꾸기·저장·되돌리기", c1["width"] < c0["width"] - 100 and 'width="' in html and abs(c2["width"] - c0["width"]) < 3, f"{c0['width']},{c1['width']},{c2['width']},{html}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 35) 번호 목록 줄에서 [] + 띄어쓰기 → 할 일
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "목록 할 일"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<ol><li>하나</li><li><a class=\"plink\" data-page=\"x1\" href=\"#/p/x1\">배회</a>\u00a0</li><li>셋</li></ol><p>끝</p>'; caretIn(e.querySelectorAll('li')[1], true); })()")
    pg.keyboard.type("[] "); pg.wait_for_timeout(80)
    pg.keyboard.type("확인"); pg.locator("#ed span.ick").click(); pg.wait_for_timeout(60)
    html = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    check("목록 줄에서 [] → 그 자리에 체크 상자 (번호 목록 그대로)·누르면 체크", html == '<ol><li>하나</li><li><a data-page="x1" href="#/p/x1" class="plink">배회</a>&nbsp;<span class="ick on"></span>&nbsp;확인</li><li>셋</li></ol><p>끝</p>', html)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 36) / 메뉴: 틀리게 쳐서 닫혀도 지우면 다시 열림
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "슬래시"); pg.click("#ed")
    pg.keyboard.type("/linkq"); pg.wait_for_timeout(80); closed = pg.locator("#pick").count() == 0
    pg.keyboard.press("Backspace"); pg.wait_for_timeout(80); reopened = pg.locator("#pick").count() == 1 and pg.locator("#pick", has_text="페이지 링크").count() == 1
    pg.keyboard.press("Backspace"); pg.keyboard.press("Backspace"); pg.wait_for_timeout(80); still = pg.locator("#pick").count() == 1
    check("/ 메뉴: 틀려서 닫혀도 지우면 다시 열림", closed and reopened and still, f"{closed},{reopened},{still}")
    pg.keyboard.press("Escape"); pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 37) 프로퍼티 설명을 드래그 → 옵션 패널 자동 채우기 / 안 고르면 빈 패널
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "프로퍼티"); pg.click("#ed")
    pg.evaluate("""(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>프로퍼티</p><p>MoveDistance</p><ul><li>데이터 타입 : Int</li><li>단위 : 1 = 1uu (100 = 1m)</li><li>동작 : 이동 거리</li></ul><p>PassThrough</p><ul><li>데이터 타입: boolean</li><li>기본 값: false</li><li>동작 : 뚫기<ul><li>AcceptanceRadius 안 먹음</li></ul></li></ul><p>끝</p>';
      const ps = e.querySelectorAll('p'); const r = document.createRange(); r.setStart(ps[0].firstChild, 0); r.setEnd(e.querySelectorAll('ul')[1].lastElementChild, 1); getSelection().removeAllRanges(); getSelection().addRange(r); saveSel(); insertKind('opts'); })()""")
    pg.wait_for_timeout(200)
    names = pg.locator('#opRows [data-f="n"]').evaluate_all("els => els.map(x => x.value)")
    ttl = pg.locator("#opTitle").input_value(); kinds = pg.locator('#opRows select').evaluate_all("els => els.map(x => x.value)")
    descs = pg.locator('#opRows [data-f="d"]').evaluate_all("els => els.map(x => x.value)")
    pg.click('[data-oe="ok"]'); pg.wait_for_timeout(150)
    # 목록 안에 문단으로 들어간 마지막 이름(PassThrough)·div 줄도 찾기
    pg.evaluate("""(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>Acc</p><ul><li>데이터 타입 : Int</li><li>동작 : 멈춤<p>PassThrough</p><ul><li>데이터 타입: boolean</li><li>기본 값: true</li></ul></li></ul><div>Third</div><ul><li>데이터 타입: Float</li></ul><p>끝</p>';
      const r = document.createRange(); r.setStart(e.firstChild.firstChild, 0); r.setEnd(e.querySelectorAll('ul')[2].lastElementChild, 1); getSelection().removeAllRanges(); getSelection().addRange(r); saveSel(); insertKind('opts'); })()""")
    pg.wait_for_timeout(200)
    names2 = pg.locator('#opRows [data-f="n"]').evaluate_all("els => els.map(x => x.value)")
    ok_fill = names2 == ["Acc", "PassThrough", "Third"] and ttl == "프로퍼티" and names == ["MoveDistance", "PassThrough"] and kinds[:2] == ["num", "check"] and "단위: 1 = 1uu" in descs[0] and "AcceptanceRadius" in descs[1]
    pg.click('[data-oe="ok"]'); pg.wait_for_timeout(150)
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>x</p>'; caretIn(e.lastElementChild, true); saveSel(); insertKind('opts'); })()"); pg.wait_for_timeout(200)
    ok_empty = pg.locator("#opTitle").input_value() == "" and pg.locator('#opRows [data-f="n"]').count() == 1
    check("드래그한 프로퍼티 설명 → 옵션 패널 자동 채우기 / 안 고르면 빈 패널", ok_fill and ok_empty, f"{ttl},{names},{names2},{kinds},{descs},{ok_empty}")
    pg.click('[data-oe="ok"]'); pg.wait_for_timeout(150)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 38) 옵션 패널: 한 번 누르면 고르기(편집 안 열림)·Delete로 지우기·지우기 단추·드래그 범위 지우기·두 번 누르면 편집
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "블록 지우기"); pg.click("#ed")
    mk = "(() => { const e = document.querySelector('#ed'); const d = JSON.stringify({ title: 'T', rows: [{ n: 'A', t: 'num', v: '1' }] }).replace(/\"/g, '&quot;'); e.innerHTML = sanitize('<p>위</p><div class=\"opts\" data-opts=\"' + d + '\"></div><p>아래</p>'); prepEditor(e); })()"
    pg.evaluate(mk); pg.wait_for_timeout(100)
    pg.locator("#ed div.opts .opv-h").click(); pg.wait_for_timeout(100)
    sel1 = pg.locator("#ed div.opts.xsel").count() == 1 and pg.locator("#opRows").count() == 0
    pg.keyboard.press("Delete"); pg.wait_for_timeout(80); gone1 = pg.locator("#ed div.opts").count() == 0
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(80); back = pg.locator("#ed div.opts").count() == 1
    pg.locator("#ed div.opts").hover(); pg.locator("#ed div.opts [data-bdel]").click(); pg.wait_for_timeout(80); gone2 = pg.locator("#ed div.opts").count() == 0
    pg.evaluate(mk); pg.wait_for_timeout(100)
    pg.evaluate("(() => { const ps = document.querySelectorAll('#ed p'); const r = document.createRange(); r.setStart(ps[0].firstChild, 1); r.setEnd(ps[1].firstChild, 1); getSelection().removeAllRanges(); getSelection().addRange(r); })()")
    pg.keyboard.press("Backspace"); pg.wait_for_timeout(80); gone3 = pg.locator("#ed div.opts").count() == 0
    pg.evaluate(mk); pg.wait_for_timeout(100); pg.locator("#ed div.opts .opv-h").dblclick(); pg.wait_for_timeout(200); opened = pg.locator("#opRows").count() == 1
    check("옵션 패널 고르기·Delete·지우기 단추·드래그 지우기·두 번 눌러 편집", sel1 and gone1 and back and gone2 and gone3 and opened, f"{sel1},{gone1},{back},{gone2},{gone3},{opened}")
    if opened: pg.click('[data-oe="ok"]'); pg.wait_for_timeout(150)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 39) 페이지 링크 고르기: 친 글자(상자 안으로 들어가도)로 검색
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "링크 검색"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<ol><li>a</li><li><br></li></ol>'; caretIn(e.querySelectorAll('li')[1]); })()")
    pg.keyboard.type("/link"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(150)
    type_ko(pg, "전투 기획"); pg.wait_for_timeout(150)
    hd = pg.inner_text("#pick") if pg.locator("#pick").count() else ""
    pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
    html = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    check("페이지 링크: 친 글자로 검색·골라 넣기", "‘전투 기획’" in hd and 'class="plink">전투 기획 개요</a>' in html and "전투 기획</li>" not in html, f"{hd[:80]},{html}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 40) // 날짜 고른 뒤 Enter → 줄 안 바뀌고 확인만
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "날짜 엔터"); pg.click("#ed")
    type_ko(pg, "마감 "); pg.keyboard.type("//"); pg.wait_for_timeout(100); popped = pg.locator(".chippop").count() == 1
    pg.keyboard.press("Enter"); pg.wait_for_timeout(100); pg.keyboard.type("x")
    html = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    check("// 날짜에서 Enter는 확인만 (줄 안 바뀜)", popped and pg.locator(".chippop").count() == 0 and html.count("<p>") == 1 and "<time" in html and "x" in html, html)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 41) 참조 시스템 상자·본문 골라 댓글
    pg.goto(URL + "#/p/cm1"); pg.wait_for_timeout(300)
    empty = pg.locator("#refBox.rb-empty").count() == 1
    pg.click("#refAdd"); pg.wait_for_timeout(100); type_ko(pg, "전투"); pg.wait_for_timeout(100); pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
    added = pg.locator("#refBox .rb-i a").count() == 1
    pg.reload(); pg.wait_for_timeout(400); kept = pg.locator("#refBox .rb-i a").count() == 1
    pg.locator("#refBox .rb-i").hover(); pg.click("#refBox [data-rx]"); pg.wait_for_timeout(200); gone = pg.locator("#refBox .rb-i").count() == 0
    check("참조 시스템: 넣기·새로고침 유지·빼기", empty and added and kept and gone, f"{empty},{added},{kept},{gone}")
    pg.evaluate("(() => { const p = document.querySelector('#pDoc p'); const r = document.createRange(); r.selectNodeContents(p); getSelection().removeAllRanges(); getSelection().addRange(r); })()")
    pg.dispatch_event("#pDoc", "mouseup"); pg.wait_for_timeout(100); btn = pg.locator("#qcBtn").count() == 1
    pg.click("#qcBtn"); pg.wait_for_timeout(300); pend = pg.locator("#cQuote", has_text="본문").count() == 1
    pg.click("#cIn"); type_ko(pg, "여기 확인"); pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(400)
    q = pg.locator("#cmtList .cquote", has_text="본문").count() == 1 and pg.locator("#pDoc mark.cqm").count() >= 1 and pg.locator("#cQuote").count() == 0
    saved = pg.evaluate("JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p => p.id === 'cm1').html")
    check("본문 글 골라서 댓글: 💬 단추·인용 붙음·본문 밑줄(저장은 안 됨)", btn and pend and q and "cqm" not in saved, f"{btn},{pend},{q},{saved}")

    # 42) 형광펜: 색 고르기·아래 절반·저장·같은 색 다시 누르면 지우기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "형광펜"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>Micro RGB TV</p>'; const r = document.createRange(); r.setStart(e.firstChild.firstChild, 0); r.setEnd(e.firstChild.firstChild, 5); getSelection().removeAllRanges(); getSelection().addRange(r); saveSel(); })()")
    pg.click('#edbar [data-act="hlm"]'); pg.locator(".menu button", has_text="초록").click(); pg.wait_for_timeout(80)
    h1 = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    half = pg.evaluate("getComputedStyle(document.querySelector('#ed mark')).backgroundImage.includes('gradient')")
    btnG = "hl-g" in pg.get_attribute("#hlBtn", "class")
    pg.click("#hlBtn"); pg.wait_for_timeout(80); h2 = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    check("형광펜 색(초록)·아래 절반·같은 색 다시 누르면 지우기", h1 == '<p><mark class="hl-g">Micro</mark> RGB TV</p>' and half and btnG and h2 == "<p>Micro RGB TV</p>", f"{h1},{half},{btnG},{h2}")
    pg.evaluate("localStorage.removeItem('wiki-hl')")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 43) 넓은 화면: 고른 글 옆에 댓글 칸·카드 (구글 문서처럼)
    vp = pg.viewport_size; pg.set_viewport_size({"width": 1900, "height": 900})
    pg.goto(URL + "#/p/cm1"); pg.wait_for_timeout(400)
    pg.evaluate("(() => { const p = document.querySelector('#pDoc p'); const r = document.createRange(); r.selectNodeContents(p); getSelection().removeAllRanges(); getSelection().addRange(r); })()")
    pg.dispatch_event("#pDoc", "mouseup"); pg.wait_for_timeout(100); pg.click("#qcBtn"); pg.wait_for_timeout(200)
    draft = pg.locator("#cRail #cDraft").count() == 1
    type_ko(pg, "옆 댓글"); pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(500)
    card = pg.locator("#cRail .rcard[data-rc]", has_text="옆 댓글").count() == 1 and pg.locator("#cDraft").count() == 0
    side = pg.evaluate("(() => { const k = document.querySelector('#cRail .rcard[data-rc]'), d = document.querySelector('#pDoc'); return k.getBoundingClientRect().left > d.getBoundingClientRect().right; })()")
    check("넓은 화면: 고른 글 옆에 댓글 칸 → 등록하면 옆에 카드", draft and card and side, f"{draft},{card},{side}")
    pg.set_viewport_size(vp)

    # 44) 플로우차트: 상자 두 번 눌러 제목 고치기·고른 상자에서 바로 글자 치기·트리 가운데 정렬·편집 단추 줄
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "플로우 고치기"); pg.click("#ed")
    fd = {"dir": "v", "nodes": [{"id": "s", "t": "시작"}, {"id": "a", "t": "타겟"}, {"id": "b", "t": "이동"}, {"id": "a1", "t": "락온"}, {"id": "b1", "t": "내가"}, {"id": "b2", "t": "대상"}, {"id": "b3", "t": "발사체"}],
          "edges": [{"a": "s", "b": "a"}, {"a": "s", "b": "b"}, {"a": "a", "b": "a1"}, {"a": "b", "b": "b1"}, {"a": "b", "b": "b2"}, {"a": "b", "b": "b3"}]}
    pg.evaluate("d => { const x = document.createElement('div'); x.className = 'flow'; x.setAttribute('data-flow', JSON.stringify(d)); const e = document.querySelector('#ed'); e.innerHTML = '<p>위</p>'; e.appendChild(x); e.insertAdjacentHTML('beforeend', '<p>끝</p>'); prepEditor(e); }", fd)
    pg.wait_for_timeout(200); pg.hover("#ed div.flow"); bar_ok = pg.locator("#ed div.flow > .xbar [data-fopen]").is_visible()
    pg.click("#ed div.flow > .xbar [data-fopen]"); pg.wait_for_timeout(300)
    def cx(i): bb = pg.locator(f'#feCanvas .fc-node[data-id="{i}"]').bounding_box(); return bb["x"] + bb["width"] / 2
    centered = abs(cx("b") - cx("b2")) < 3 and abs(cx("a") - cx("a1")) < 3
    pg.locator('#feCanvas .fc-node[data-id="a1"]').dblclick(); pg.wait_for_timeout(100)
    inl = pg.locator("#feCanvas .fe-inl").count() == 1
    pg.keyboard.press("Control+a"); type_ko(pg, "락온 대상"); pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
    t1 = pg.locator('#feCanvas .fc-node[data-id="a1"] .fc-t').inner_text().strip()
    pg.locator('#feCanvas .fc-node[data-id="b3"]').click(); pg.wait_for_timeout(80); pg.keyboard.press("P"); pg.keyboard.type("roj"); pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
    t2 = pg.locator('#feCanvas .fc-node[data-id="b3"] .fc-t').inner_text().strip()
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(100); t3 = pg.locator('#feCanvas .fc-node[data-id="b3"] .fc-t').inner_text().strip()
    check("플로우: 편집 단추 줄·트리 가운데 정렬·두 번 눌러 제목 고치기·바로 치기·되돌리기", bar_ok and centered and inl and t1 == "락온 대상" and t2 == "Proj" and t3 == "발사체", f"{bar_ok},{centered},{inl},{t1},{t2},{t3}")
    pg.click('[data-fe="cancel"]'); pg.wait_for_timeout(150)
    if pg.locator('.fe-text [data-t="ok"]').count(): pg.click('.fe-text [data-t="ok"]'); pg.wait_for_timeout(150)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 45) 플로우 보기: 가지 접기(+N)·이 가지만 보기·연결 페이지 플로우 이어 보기·단계 띠
    sub = {"dir": "v", "nodes": [{"id": "x", "t": "직선 이동"}, {"id": "y", "t": "곡선 이동"}], "edges": []}
    big = {"dir": "v", "lanes": ["A", "B", "C"], "nodes": [{"id": "s", "t": "시작"}, {"id": "t", "t": "타겟"}, {"id": "m", "t": "이동"}, {"id": "a", "t": "락온"}, {"id": "b", "t": "몬스터"}, {"id": "m1", "t": "내가"}],
           "edges": [{"a": "s", "b": "t"}, {"a": "s", "b": "m"}, {"a": "t", "b": "a"}, {"a": "t", "b": "b"}, {"a": "m", "b": "m1"}]}
    for title, fdata in [("이동 상세 플로우", sub), ("전투 플로우", big)]:
        pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", title); pg.click("#ed")
        pg.evaluate("d => { if (d.lanes) d.nodes[2].lp = pages.find(p => p.title === '이동 상세 플로우').id; const x = document.createElement('div'); x.className = 'flow'; x.setAttribute('data-flow', JSON.stringify(d)); const e = document.querySelector('#ed'); e.innerHTML = ''; e.appendChild(x); }", fdata)
        pg.click("#edSave"); pg.wait_for_timeout(400)
    bands = pg.locator("#pDoc .fc-band").count() == 3
    pg.locator('#pDoc .fc-node[data-id="t"]').hover(); pg.click('#pDoc [data-fold="t"]'); pg.wait_for_timeout(150)
    folded = pg.locator('#pDoc .fc-node[data-id="a"]').count() == 0 and pg.locator('#pDoc [data-fold="t"]').inner_text().strip() == "+2"
    pg.click('#pDoc [data-fold="t"]'); pg.wait_for_timeout(150); unf = pg.locator('#pDoc .fc-node[data-id="a"]').count() == 1
    pg.click('#pDoc [data-mg="m"]'); pg.wait_for_timeout(150); merged = pg.locator('#pDoc .fc-node.fc-merged').count() == 2
    pg.locator('#pDoc .fc-node[data-id="m"] .fc-t').click(); pg.click('#pDoc [data-fb="focus"]'); pg.wait_for_timeout(150)
    foc = pg.locator('#pDoc .fc-node[data-id="t"]').count() == 0 and pg.locator('#pDoc .fc-node[data-id="m1"]').count() == 1 and pg.locator("#pDoc .fc-crumb", has_text="이동").count() == 1
    pg.click('#pDoc [data-fb="unfocus"]'); pg.wait_for_timeout(150); back_all = pg.locator('#pDoc .fc-node[data-id="t"]').count() == 1
    check("플로우 보기: 단계 띠·가지 접기(+2)·펼치기·이어 보기·이 가지만·전체로", bands and folded and unf and merged and foc and back_all, f"{bands},{folded},{unf},{merged},{foc},{back_all}")

    # 46) 플로우 편집기: 링크 칸에서 페이지 이름으로 검색해 고르기·웹 주소·빼기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "링크 검색 플로우"); pg.click("#ed")
    pg.evaluate("insertKind('flow')"); pg.wait_for_timeout(300); pg.click('[data-fe="add"]'); pg.wait_for_timeout(200)
    pg.click("#feSide .pk-in"); pg.wait_for_timeout(100); type_ko(pg, "이동 상세"); pg.wait_for_timeout(100)
    opts = pg.locator("#feSide .pk-list button").all_inner_texts()
    pg.keyboard.press("Enter"); pg.wait_for_timeout(150)
    got = pg.locator("#feSide .pk-in").input_value()
    pg.click("#feSide .pk-in"); pg.keyboard.press("Control+a"); pg.keyboard.type("https://example.com/a"); pg.wait_for_timeout(80); pg.keyboard.press("Enter"); pg.wait_for_timeout(150)
    url = pg.locator('#feSide [data-f="lu"]').input_value() == "https://example.com/a"
    pg.click("#feSide [data-lpx]"); pg.wait_for_timeout(100); cleared = pg.locator("#feSide .pk-in").input_value() == ""
    check("플로우 링크: 이름으로 검색·웹 주소·빼기", len(opts) >= 1 and all("이동 상세" in o for o in opts) and "이동 상세" in got and url and cleared, f"{opts},{got},{url},{cleared}")
    pg.click('[data-fe="cancel"]'); pg.wait_for_timeout(150)
    if pg.locator('.fe-text [data-t="ok"]').count(): pg.click('.fe-text [data-t="ok"]'); pg.wait_for_timeout(150)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 47) 플로우 편집기 줌: + 단추·Ctrl+휠·맞추기·빈 곳 끌어 이동
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "줌"); pg.click("#ed")
    pg.evaluate("insertKind('flow')"); pg.wait_for_timeout(300)
    for _ in range(3): pg.click('[data-fe="add"]'); pg.wait_for_timeout(80)
    z0 = pg.locator('[data-fe="zfit"]').inner_text(); pg.click('[data-fe="zin"]'); pg.wait_for_timeout(80); z1 = pg.locator('[data-fe="zfit"]').inner_text()
    bb = pg.locator("#feCanvas .fc-scroll").bounding_box(); pg.mouse.move(bb["x"] + 200, bb["y"] + 200); pg.keyboard.down("Control"); pg.mouse.wheel(0, 300); pg.keyboard.up("Control"); pg.wait_for_timeout(100)
    z2 = pg.locator('[data-fe="zfit"]').inner_text()
    pg.click('[data-fe="add"]'); pg.wait_for_timeout(100); z3 = pg.locator('[data-fe="zfit"]').inner_text()
    for _ in range(6): pg.click('[data-fe="zin"]'); pg.wait_for_timeout(30)
    pg.click('#feCanvas .fc-node >> nth=0'); pg.wait_for_timeout(80)
    pg.evaluate("(() => { const s = document.querySelector('#feCanvas .fc-scroll'); s.scrollLeft = 150; })()")
    sl0 = pg.evaluate("document.querySelector('#feCanvas .fc-scroll').scrollLeft"); pg.click('#feSide [data-nc="blue"]'); pg.wait_for_timeout(100)
    sl1 = pg.evaluate("document.querySelector('#feCanvas .fc-scroll').scrollLeft")
    check("플로우 편집기 줌: +·Ctrl+휠·고쳐도 줌·화면 위치 유지", z0 == "100%" and z1 == "115%" and z2 != z1 and z3 == z2 and sl1 == sl0, f"{z0},{z1},{z2},{z3},{sl0},{sl1}")
    pg.click('[data-fe="cancel"]'); pg.wait_for_timeout(150)
    if pg.locator('.fe-text [data-t="ok"]').count(): pg.click('.fe-text [data-t="ok"]'); pg.wait_for_timeout(150)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 48) 플로우 편집기: 그림 칸이 창을 채움·두 번째 부모가 있어도 처음 부모 밑에·상자 끌어서 형제 순서 바꾸기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "순서 끌기"); pg.click("#ed")
    fd = {"dir": "v", "nodes": [{"id": "s", "t": "시작"}, {"id": "k", "t": "공격"}, {"id": "h", "t": "피격"}, {"id": "a", "t": "가"}, {"id": "b", "t": "나"}, {"id": "c", "t": "다"}],
          "edges": [{"a": "s", "b": "k"}, {"a": "s", "b": "h"}, {"a": "k", "b": "h"}, {"a": "h", "b": "a"}, {"a": "h", "b": "b"}, {"a": "h", "b": "c"}]}
    pg.evaluate("d => { const x = document.createElement('div'); x.className = 'flow'; x.setAttribute('data-flow', JSON.stringify(d)); const e = document.querySelector('#ed'); e.innerHTML = ''; e.appendChild(x); prepEditor(e); openFlowEditor(x); }", fd)
    pg.wait_for_timeout(400)
    fill = pg.evaluate("(() => { const c = document.querySelector('#feCanvas').getBoundingClientRect(), s = document.querySelector('#feCanvas .fc-scroll').getBoundingClientRect(); return s.height > c.height - 4; })()")
    yy = lambda i: pg.locator(f'#feCanvas .fc-node[data-id="{i}"]').bounding_box()["y"]
    same_row = abs(yy("k") - yy("h")) < 2
    order = lambda: [x for x in pg.evaluate("[...document.querySelectorAll('#feCanvas .fc-node')].filter(n => ['a','b','c'].includes(n.dataset.id)).sort((p, q) => p.getBoundingClientRect().x - q.getBoundingClientRect().x).map(n => n.dataset.id)")]
    o1 = order(); ba = pg.locator('#feCanvas .fc-node[data-id="a"]').bounding_box(); bc = pg.locator('#feCanvas .fc-node[data-id="c"]').bounding_box()
    pg.mouse.move(ba["x"] + 20, ba["y"] + 10); pg.mouse.down(); pg.mouse.move(bc["x"] + bc["width"] - 10, bc["y"] + 10, steps=8); pg.mouse.up(); pg.wait_for_timeout(200)
    o2 = order()
    check("플로우 편집기: 그림 칸 꽉 참·처음 부모 밑에·상자 끌어서 형제 순서", fill and same_row and o1 == ["a", "b", "c"] and o2 == ["b", "c", "a"], f"{fill},{same_row},{o1},{o2}")
    pg.click('[data-fe="cancel"]'); pg.wait_for_timeout(150)
    if pg.locator('.fe-text [data-t="ok"]').count(): pg.click('.fe-text [data-t="ok"]'); pg.wait_for_timeout(150)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 49) 플로우 편집기: 빈 곳 끌어 네모로 여러 개 고르기·한꺼번에 색·삭제 / 긴 제목은 상자 안에서 줄바꿈
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "여러 개 고르기"); pg.click("#ed")
    fd = {"dir": "v", "nodes": [{"id": "s", "t": "시작"}, {"id": "a", "t": "가"}, {"id": "b", "t": "나"}, {"id": "c", "t": "Addtive(HitboneCurveVeryLongName)"}], "edges": [{"a": "s", "b": "a"}, {"a": "s", "b": "b"}, {"a": "s", "b": "c"}]}
    pg.evaluate("d => { const x = document.createElement('div'); x.className = 'flow'; x.setAttribute('data-flow', JSON.stringify(d)); const e = document.querySelector('#ed'); e.innerHTML = ''; e.appendChild(x); prepEditor(e); openFlowEditor(x); }", fd)
    pg.wait_for_timeout(400)
    fits = pg.evaluate("(() => { const n = document.querySelector('#feCanvas .fc-node[data-id=\"c\"]'), t = n.querySelector('.fc-t'); return t.scrollWidth <= n.clientWidth; })()")
    ba = pg.locator('#feCanvas .fc-node[data-id="a"]').bounding_box(); bb = pg.locator('#feCanvas .fc-node[data-id="b"]').bounding_box()
    pg.mouse.move(ba["x"] - 12, ba["y"] - 12); pg.mouse.down(); pg.mouse.move(bb["x"] + bb["width"] + 6, bb["y"] + bb["height"] + 12, steps=8); pg.mouse.up(); pg.wait_for_timeout(150)
    multi = pg.locator("#feSide", has_text="상자 2개 고름").count() == 1 and pg.locator("#feCanvas .fc-node.on").count() == 2
    pg.click('#feSide [data-mc="green"]'); pg.wait_for_timeout(100); green = pg.locator("#feCanvas .fc-node.c-green").count() == 2
    pg.locator('#feCanvas .fc-node[data-id="c"]').click(modifiers=["Shift"]); pg.wait_for_timeout(80); three = pg.locator("#feSide", has_text="상자 3개 고름").count() == 1
    pg.keyboard.press("Delete"); pg.wait_for_timeout(100); left = pg.locator("#feCanvas .fc-node").count() == 1
    check("플로우 편집기: 네모로 여러 개 고르기·색 한꺼번에·Shift+클릭 더하기·Delete / 긴 제목 줄바꿈", fits and multi and green and three and left, f"{fits},{multi},{green},{three},{left}")
    pg.click('[data-fe="cancel"]'); pg.wait_for_timeout(150)
    if pg.locator('.fe-text [data-t="ok"]').count(): pg.click('.fe-text [data-t="ok"]'); pg.wait_for_timeout(150)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 50) 페이지 편집 중 플로우: 상자 두 번 눌러도 링크로 안 가고 플로우차트 편집이 열림
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "편집 중 링크"); pg.click("#ed")
    pg.evaluate("(() => { const d = { dir: 'v', nodes: [{ id: 'a', t: '타겟', lp: pages[0].id }], edges: [] }; const x = document.createElement('div'); x.className = 'flow'; x.setAttribute('data-flow', JSON.stringify(d)); const e = document.querySelector('#ed'); e.innerHTML = '<p>위</p>'; e.appendChild(x); prepEditor(e); })()")
    pg.wait_for_timeout(200); h0 = pg.evaluate("location.hash")
    pg.locator('#ed .fc-node[data-id="a"]').dblclick(); pg.wait_for_timeout(300)
    stay = pg.evaluate("location.hash") == h0 and pg.locator("#feCanvas").count() == 1
    check("페이지 편집 중 플로우 상자 두 번 누르기 → 링크 말고 편집 창", stay, f"{h0},{pg.evaluate('location.hash')}")
    if pg.locator('[data-fe="cancel"]').count(): pg.click('[data-fe="cancel"]'); pg.wait_for_timeout(150)
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 51) 타임라인(몽타주): 엑셀 붙여 넣기·트랙 묶음·재생 헤드 옮기면 이기는 것·흐름 목록·저장
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "카메라 흐름"); pg.click("#ed")
    pg.evaluate("insertKind('tline')"); pg.wait_for_timeout(300)
    rows_t = "최상위\tLevel Sequence\t보스 연출\t2\t3.5\t\n상태\tLock On\t락온\t0.8\t2.6\t\n베이스\tBattle\t전투 캠\t0\t5\t\n노티파이\tNotify\tHit\t1.2\t\t"
    pg.evaluate("t => { const inp = document.querySelector('#tlRows [data-f=\"n\"]'); const dt = new DataTransfer(); dt.setData('text/plain', t); inp.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true })); }", rows_t)
    pg.wait_for_timeout(200); nrows = pg.locator("#tlRows tr").count()
    pg.click('[data-te="ok"]'); pg.wait_for_timeout(200); pg.click("#edSave"); pg.wait_for_timeout(500)
    tracks = pg.locator("#pDoc .tl-tn").count(); notes = pg.locator("#pDoc .tl-nt").count()
    w = pg.locator("#pDoc .tl-w").bounding_box(); pps = pg.evaluate("(() => { const s = document.querySelector('#pDoc .tl-st'); return null; })()")
    pg.evaluate("(() => {})()")
    # 2.2초 근처로 헤드 옮기기: 눈금 2.0s 위치 이용
    tk = pg.locator("#pDoc .tl-tk", has_text="2.0s").bounding_box() if pg.locator("#pDoc .tl-tk", has_text="2.0s").count() else pg.locator("#pDoc .tl-tk", has_text="2s").bounding_box()
    pg.mouse.click(tk["x"] + 8, w["y"] + 60); pg.wait_for_timeout(150)
    now = pg.locator("#pDoc .tl-now").inner_text()
    pg.click('#pDoc [data-tb="flow"]'); pg.wait_for_timeout(100); evs = pg.locator("#pDoc .tl-ev").count()
    check("타임라인: 붙여 넣기·트랙 4줄·노티파이·헤드 옮기면 이기는 것(보스 연출)·흐름 목록", nrows == 4 and tracks == 4 and notes == 1 and "보스 연출" in now and "락온" in now and evs == 7, f"{nrows},{tracks},{notes},{now},{evs}")

    # 52) 타임라인: 같은 트랙에 여러 막대·뒤 빗금
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "빗금"); pg.click("#ed")
    pg.evaluate("(() => { const d = { items: [{ g: '스테이트', t: 'State', n: '공격', s: 0, e: 1, bo: 0.5 }, { g: '스테이트', t: 'State', n: '회복', s: 1, e: 2 }] }; const x = document.createElement('div'); x.className = 'tline'; x.setAttribute('data-tline', JSON.stringify(d)); const e = document.querySelector('#ed'); e.innerHTML = ''; e.appendChild(x); })()")
    pg.click("#edSave"); pg.wait_for_timeout(500)
    one_row = pg.locator("#pDoc .tl-tn").count() == 1 and pg.locator("#pDoc .tl-st").count() == 2
    hb = pg.locator("#pDoc .tl-st", has_text="공격").locator(".tl-hb").count() == 1
    st_w = pg.locator("#pDoc .tl-st", has_text="공격").bounding_box()["width"]; hb_w = pg.locator("#pDoc .tl-hb").bounding_box()["width"]
    check("타임라인: 같은 트랙에 두 막대·뒤 빗금 0.5초(막대의 절반)", one_row and hb and abs(hb_w - st_w / 2) < 3, f"{one_row},{hb},{st_w},{hb_w}")

    # 53) 언리얼 데이터 테이블 CSV·JSON·(Key=Value) 붙여 넣기 → 표
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "데이터 테이블"); pg.click("#ed")
    csv = '---,Damage,Name,Tags\nRow_1,10.000000,"Slash, heavy","(A=1)"\nRow_2,2.500000,Thrust,\n'
    js = '[{"Name":"Row_1","Damage":10.0,"Hit":{"X":1,"Y":2}},{"Name":"Row_2","Damage":2.5}]'
    st = '(MoveDistance=1000,MoveTime=2.000000,Curve=(X=1.000000,Y=0.500000),bPassThrough=False)'
    g = pg.evaluate("a => a.map(t => dataGrid(t))", [csv, js, st, "그냥 문장, 쉼표 하나\n두 번째 줄"])
    ok_csv = g[0] == [["Name", "Damage", "Name", "Tags"], ["Row_1", "10", "Slash, heavy", "(A=1)"], ["Row_2", "2.5", "Thrust", ""]]
    ok_js = g[1][0] == ["Name", "Damage", "Hit"] and g[1][1][2] == '{"X":1,"Y":2}' and g[1][2][1] == "2.5"
    ok_st = g[2][0] == ["이름", "값"] and ["MoveTime", "2"] in g[2] and ["Curve", "(X=1.000000,Y=0.500000)"] in g[2]
    ok_txt = g[3] is None
    pg.evaluate("t => { const dt = new DataTransfer(); dt.setData('text/plain', t); document.querySelector('#ed').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }", csv)
    pg.wait_for_timeout(150); tbl = pg.locator("#ed table th").count() == 4 and pg.locator("#ed table tbody tr").count() == 2
    check("언리얼 CSV·JSON·구조체 글 → 표 / 보통 글은 그대로", ok_csv and ok_js and ok_st and ok_txt and tbl, f"{g},{tbl}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 54) 백업 내려받기(이 브라우저 모드) → 파일 내용 확인
    with pg.expect_download() as dl:
        pg.evaluate("(() => { const b = document.createElement('button'), m = document.createElement('span'); backupWiki(b, m); })()")
    fp = dl.value.path(); bk = json.load(open(fp, encoding="utf8"))
    conv = pg.evaluate("bkPlain({ a: { toMillis: () => 5 }, b: [1, { c: 2 }] })")
    check("백업 내려받기: 디자인 위키 파일·페이지 들어 있음·시간 값 변환", bk.get("app") == "design-wiki" and len(bk.get("local", {}).get("pages", [])) > 3 and conv == {"a": {"__ts": 5}, "b": [1, {"c": 2}]}, f"{bk.get('app')},{list(bk.get('local', {}).keys())},{conv}")

    # 55) 사진 올리기 전 다시 그리기(위치정보 지움·큰 사진 줄임) / 설정 문서에 이메일 안 남김
    r = pg.evaluate("""(async () => { const c = document.createElement('canvas'); c.width = 4000; c.height = 1000; c.getContext('2d').fillRect(0, 0, 10, 10);
      const b = await new Promise(r => c.toBlob(r, 'image/jpeg', .9)); const f = new File([b], 'IMG_0001.JPG', { type: 'image/jpeg' }); const o = await cleanImage(f);
      const bm = await createImageBitmap(o); const g = new File([b], 'a.gif', { type: 'image/gif' }); return [o !== f, o.type, bm.width, (await cleanImage(g)) === g]; })()""")
    src_ok = "by: me().email }, { merge: true })" not in open(ROOT + "/index.html", encoding="utf8").read()
    check("사진 다시 그려 올림(2560px로 줄임·GIF는 그대로)·설정에 이메일 안 남김", r == [True, "image/jpeg", 2560, True] and src_ok, f"{r},{src_ok}")

    # 56) 맨 끝 빈 줄(Enter)은 저장 안 함
    out = pg.evaluate("trimTail('<p>가</p><ul><li>나<br></li></ul><table><tbody><tr><td>x<br></td><td><br></td></tr></tbody></table><p><br></p><p>&nbsp;</p><p><br></p>')")
    check("맨 끝 빈 줄·칸 끝 줄바꿈 안 남김", out == '<p>가</p><ul><li>나</li></ul><table><tbody><tr><td>x</td><td></td></tr></tbody></table>', out)

    # 57) 댓글도 끝 빈 줄 안 남김
    pg.goto(URL + "#/p/cm1"); pg.wait_for_timeout(300); pg.click("#cIn"); type_ko(pg, "끝줄 시험"); pg.keyboard.press("Enter"); pg.keyboard.press("Enter"); pg.keyboard.press("Control+Enter"); pg.wait_for_timeout(400)
    last = pg.locator("#cmtList .cmt .ct").last.inner_html()
    check("댓글 끝 빈 줄 안 남김", "끝줄 시험" in last and not last.rstrip().endswith("<p><br></p>"), last)

    # 58) 표 전체 너비: 오른쪽 끝 끌기·너비 메뉴·저장·두 번 눌러 되돌리기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "표 너비"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<table><tbody><tr><td>a</td><td>b</td></tr></tbody></table><p>끝</p>'; })()")
    tb = pg.locator("#ed table").bounding_box(); y = tb["y"] + tb["height"] / 2
    pg.mouse.move(tb["x"] + tb["width"] - 2, y); pg.mouse.down(); pg.mouse.move(tb["x"] + tb["width"] * 0.5, y, steps=6); pg.mouse.up(); pg.wait_for_timeout(100)
    w1 = pg.locator("#ed table").bounding_box()["width"]; dw = pg.get_attribute("#ed table", "data-w")
    pg.locator("#ed td").first.click(); pg.wait_for_timeout(100); pg.click('.tblbar [data-t="w"]'); pg.locator(".menu button", has_text="1/4").click(); pg.wait_for_timeout(80)
    w2 = pg.get_attribute("#ed table", "data-w")
    pg.click("#edSave"); pg.wait_for_timeout(400)
    saved = pg.locator('#pDoc table[data-w="25"]').count() == 1 and pg.locator("#pDoc table").bounding_box()["width"] < tb["width"] * 0.3
    check("표 너비: 끌어서 줄이기·메뉴 1/4·저장", abs(w1 - tb["width"] * 0.5) < tb["width"] * 0.06 and dw and w2 == "25" and saved, f"{w1},{tb['width']},{dw},{w2},{saved}")

    # 59) 표 칸에서 ↓↑로 위아래 칸 이동 (빈 칸 포함, 맨 아래면 표 다음 줄)
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "칸 이동"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<table><tbody><tr><td>IdleState</td><td>자유상태</td></tr><tr><td>DamageState</td><td></td></tr><tr><td>DeadState</td><td></td></tr></tbody></table><p>끝</p>'; prepEditor(e); caretIn(e.querySelectorAll('td')[1], true); })()")
    cellOf = lambda: pg.evaluate("(() => { const n = getSelection().anchorNode; const c = (n.nodeType === 1 ? n : n.parentElement).closest('td,p'); return c.tagName === 'P' ? 'P:' + c.textContent : [...document.querySelectorAll('#ed td')].indexOf(c); })()")
    pg.keyboard.press("ArrowDown"); a1 = cellOf(); pg.keyboard.press("ArrowDown"); a2 = cellOf(); pg.keyboard.press("ArrowDown"); a3 = cellOf(); pg.keyboard.press("ArrowUp"); a4 = cellOf()
    check("표 칸 ↓↑ 이동 (빈 칸·표 밖으로)", [a1, a2, a3, a4] == [3, 5, "P:끝", 5], f"{[a1, a2, a3, a4]}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 60) 칸 너비 정한 표에서 열 추가해도 새 열이 보임
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "열 추가"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<table><tbody><tr><td width=\"30%\">a</td><td width=\"70%\">b</td></tr><tr><td>c</td><td></td></tr></tbody></table><p>x</p>'; prepEditor(e); })()")
    pg.locator("#ed td").first.click(); pg.wait_for_timeout(100); pg.click('.tblbar [data-t="ca"]'); pg.wait_for_timeout(100)
    ws = pg.evaluate("[...document.querySelectorAll('#ed tr:first-child td')].map(c => Math.round(c.getBoundingClientRect().width))")
    check("너비 정한 표에 열 추가 → 새 열도 보임", len(ws) == 3 and min(ws) > 60, f"{ws}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 61) 표 여러 칸 고르기(끌기·Shift+클릭)·비우기·합치기·엑셀 붙여 넣기 / 칸 안 [] 체크 상자
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "여러 칸"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<table><tbody><tr><td>a</td><td>b</td><td>c</td></tr><tr><td>d</td><td>e</td><td>f</td></tr><tr><td>g</td><td>h</td><td>i</td></tr></tbody></table><p>x</p>'; prepEditor(e); })()")
    td = lambda i: pg.locator("#ed td").nth(i).bounding_box()
    ta, tb4 = td(0), td(4); pg.mouse.move(ta["x"] + 10, ta["y"] + 10); pg.mouse.down(); pg.mouse.move(tb4["x"] + 20, tb4["y"] + 10, steps=6); pg.mouse.up(); pg.wait_for_timeout(100)
    n_sel = pg.locator("#ed td.tsel").count(); bar_n = pg.locator(".tblbar .tb-n").inner_text() if pg.locator(".tblbar .tb-n").count() else ""
    pg.keyboard.press("Delete"); pg.wait_for_timeout(80); txt = pg.evaluate("[...document.querySelectorAll('#ed td')].map(c => c.textContent).join('')")
    pg.locator("#ed td").nth(6).click(); pg.locator("#ed td").nth(7).click(modifiers=["Shift"]); pg.wait_for_timeout(80); pg.click('.tblbar [data-t="mg"]'); pg.wait_for_timeout(80)
    merged = pg.evaluate("(() => { const c = document.querySelectorAll('#ed tr')[2].cells; return [c.length, c[0].colSpan, c[0].textContent]; })()")
    pg.locator("#ed td").nth(2).click(); pg.wait_for_timeout(50)
    pg.evaluate("(() => { const dt = new DataTransfer(); dt.setData('text/plain', '1\\t2\\n3\\t4'); const c = document.querySelectorAll('#ed td')[2]; caretIn(c, true); c.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); })()".replace("\\\\", "\\"))
    pg.wait_for_timeout(100); grid = pg.evaluate("[...document.querySelectorAll('#ed tr')].map(r => [...r.cells].map(c => c.textContent))")
    pg.keyboard.press("Escape"); pg.locator("#ed td").nth(0).click(); pg.keyboard.type("[] "); pg.wait_for_timeout(80); ick = pg.locator("#ed td span.ick").count() == 1
    check("표 여러 칸: 끌어 고르기·Delete·Shift+클릭 합치기·엑셀 붙여 넣기·칸 안 [] 체크", n_sel == 4 and "4칸" in bar_n and txt == "cfghi" and merged == [2, 2, "gh"] and grid[0][-2:] == ["1", "2"] and grid[1][-2:] == ["3", "4"] and ick, f"{n_sel},{bar_n},{txt},{merged},{grid},{ick}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 62) 차트·타임라인·간트·옵션 패널이 페이지 맨 끝에 있어도 저장하면 남아 있음
    keep = pg.evaluate("trimTail('<p>a</p><div class=\"gantt\" data-gantt=\"{}\"></div><div class=\"tline\" data-tline=\"{}\"></div><div class=\"opts\" data-opts=\"{}\"></div><div class=\"toc\"></div><div class=\"flow\" data-flow=\"{}\"></div><p><br></p>')")
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "끝 차트 저장"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>위</p>'; const d = { dir: 'v', nodes: [{ id: 'a', t: '시작' }], edges: [] }; const x = document.createElement('div'); x.className = 'flow'; x.setAttribute('data-flow', JSON.stringify(d)); e.appendChild(x); const y = document.createElement('div'); y.className = 'tline'; y.setAttribute('data-tline', JSON.stringify({ items: [{ t: 'A', n: 'a', s: 0, e: 1 }] })); e.appendChild(y); prepEditor(e); })()")
    pg.click("#edSave"); pg.wait_for_timeout(500)
    after = pg.locator("#pDoc .fc-node").count() == 1 and pg.locator("#pDoc .tl-st").count() == 1
    check("맨 끝 플로우·타임라인·간트·옵션 패널이 저장 후에도 남음", all(k in keep for k in ['class="gantt"', 'class="tline"', 'class="opts"', 'class="toc"', 'class="flow"']) and "<p><br></p>" not in keep and after, f"{keep},{after}")

    # 63) 플로우 윗줄은 만든 순서 고정(접어도 안 움직임)·새 상자는 맨 오른쪽
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "윗줄 고정"); pg.click("#ed")
    fd = {"dir": "v", "nodes": [{"id": "t", "t": "타겟"}, {"id": "k", "t": "공격"}, {"id": "m", "t": "이동"}, {"id": "k1", "t": "히트"}, {"id": "k2", "t": "알림"}, {"id": "k3", "t": "피격"}, {"id": "m1", "t": "내가"}],
          "edges": [{"a": "k", "b": "k1"}, {"a": "k", "b": "k2"}, {"a": "k", "b": "k3"}, {"a": "m", "b": "m1"}]}
    pg.evaluate("d => { const x = document.createElement('div'); x.className = 'flow'; x.setAttribute('data-flow', JSON.stringify(d)); const e = document.querySelector('#ed'); e.innerHTML = ''; e.appendChild(x); }", fd)
    pg.click("#edSave"); pg.wait_for_timeout(500)
    order = lambda: pg.evaluate("[...document.querySelectorAll('#pDoc .fc-node')].filter(n => ['t','k','m'].includes(n.dataset.id)).sort((a, b) => a.getBoundingClientRect().x - b.getBoundingClientRect().x).map(n => n.dataset.id)")
    o1 = order(); pg.locator('#pDoc .fc-node[data-id="k"]').hover(); pg.click('#pDoc [data-fold="k"]'); pg.wait_for_timeout(150); o2 = order()
    check("플로우 윗줄 만든 순서 고정·접어도 순서 그대로", o1 == ["t", "k", "m"] and o2 == ["t", "k", "m"], f"{o1},{o2}")

    # 64) 표 행↔열 바꾸기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "행열"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<table><tbody><tr><th>State</th><th>이동</th><th>공격</th></tr><tr><td>Free</td><td>o</td><td>o</td></tr><tr><td>Dead</td><td>x</td><td>x</td></tr></tbody></table><p>x</p>'; prepEditor(e); })()")
    pg.locator("#ed td").first.click(); pg.wait_for_timeout(80); pg.click('.tblbar [data-t="tp"]'); pg.wait_for_timeout(80)
    g = pg.evaluate("[...document.querySelectorAll('#ed tr')].map(r => [...r.cells].map(c => c.tagName + ':' + c.textContent))")
    check("표 행↔열 바꾸기 (첫 열이 머리 행)", g == [["TH:State", "TH:Free", "TH:Dead"], ["TD:이동", "TD:o", "TD:x"], ["TD:공격", "TD:o", "TD:x"]], f"{g}")
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 65) 글자 크기: 본문 줄·표 전체
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "글자 크기"); pg.click("#ed")
    pg.evaluate("(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>본문</p><table><tbody><tr><td>칸</td></tr></tbody></table><p>끝</p>'; prepEditor(e); caretIn(e.querySelector('p'), true); saveSel(); })()")
    pg.select_option("#fsSel", "fs-2"); pg.wait_for_timeout(50)
    pg.evaluate("(() => { caretIn(document.querySelector('#ed td'), true); saveSel(); })()"); pg.select_option("#fsSel", "fs-1"); pg.wait_for_timeout(50)
    html = pg.evaluate("sanitize(document.querySelector('#ed').innerHTML)")
    pg.click("#edSave"); pg.wait_for_timeout(400)
    sz = pg.evaluate("[getComputedStyle(document.querySelector('#pDoc p')).fontSize, getComputedStyle(document.querySelector('#pDoc td')).fontSize]")
    check("글자 크기: 본문 줄 작게·표 전체 아주 작게·저장", '<p class="fs-2">본문</p>' in html and '<table class="fs-1">' in html and sz == ["13.5px", "12px"], f"{html},{sz}")

    # 66) 목록 한 칸·문단 하나를 복사해 붙여 넣으면 글머리 없이 글만
    r = pg.evaluate("[oneLine('<ul><li><ul><li>피격된 대상을 <b>밀어낼</b> 거리</li></ul></li></ul>'), oneLine('<p>한 줄</p>'), oneLine('<ul><li>a</li><li>b</li></ul>'), oneLine('<p>a</p><p>b</p>')]")
    check("한 줄 붙여 넣기는 글머리·문단 빼고 글만 (여러 줄은 그대로)", r == ["피격된 대상을 <b>밀어낼</b> 거리", "한 줄", "<ul><li>a</li><li>b</li></ul>", "<p>a</p><p>b</p>"], f"{r}")

    # 67) 글머리 두 개 겹침 정리
    r = pg.evaluate("[sanitize('<ul><li>Guard_ForceX<ul><li>밀어낼 거리</li></ul></li><li><ul><li>가드한 대상을 밀어낼 거리</li></ul></li></ul>'), sanitize('<ul><li><ul><li>a</li><li>b</li></ul></li><li>c</li></ul>')]")
    check("글머리 겹침: 자기 글 없는 칸은 앞 칸 밑으로/위로", r == ["<ul><li>Guard_ForceX<ul><li>밀어낼 거리</li></ul><ul><li>가드한 대상을 밀어낼 거리</li></ul></li></ul>", "<ul><li>a</li><li>b</li><li>c</li></ul>"], f"{r}")
    # 표째 드래그 → 옵션 패널 (머리 행으로 열 찾기, ENUM 선택지, None = 빈 값) / 표 칸 여러 개 고른 상태에서도
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "표옵션"); pg.click("#ed")
    pg.evaluate(r"""(() => { const e = document.querySelector('#ed'); e.innerHTML = '<p>Task : SetFlagValue</p><ol><li>값을 바꾼다.</li></ol><table><tbody><tr><th>프로퍼티</th><th>데이터 타입</th><th>기본 값</th><th>동작</th></tr><tr><td>FlagName</td><td>Name</td><td>None</td><td>바꿀 플래그 이름</td></tr><tr><td>Operation</td><td>ENUM (Set / Add / Clear)</td><td>Set</td><td>값을 어떻게</td></tr><tr><td>Duration</td><td>Float</td><td>0</td><td>만료 시간</td></tr></tbody></table><p>끝</p>';
      const r = document.createRange(); r.setStart(e.firstChild.firstChild, 0); r.setEnd(e.querySelector('table').nextElementSibling.firstChild, 0); getSelection().removeAllRanges(); getSelection().addRange(r); saveSel(); insertKind('opts'); })()""")
    pg.wait_for_timeout(200)
    tn = pg.locator('#opRows [data-f="n"]').evaluate_all("els => els.map(x => x.value)"); tk = pg.locator('#opRows select').evaluate_all("els => els.map(x => x.value)")
    tv = pg.locator('#opRows [data-f="v"]').evaluate_all("els => els.map(x => x.value)"); td_ = pg.locator('#opRows [data-f="d"]').evaluate_all("els => els.map(x => x.value)"); tt = pg.locator("#opTitle").input_value()
    pg.click('[data-oe="ok"]'); pg.wait_for_timeout(150)
    tbl_ok = tt == "Task : SetFlagValue" and tn == ["FlagName", "Operation", "Duration"] and tk == ["text", "enum", "num"] and tv[:3] == ["", "Set", "0"] and "선택지: Set / Add / Clear" in td_[1] and "타입: Name" in td_[0]
    pg.evaluate("""(() => { const t = document.querySelector('#ed table'); tsel = { tbl: t, r0: 0, c0: 0, r1: 1, c1: 1 }; paintTsel(); getSelection().removeAllRanges(); insertKind('opts'); })()"""); pg.wait_for_timeout(200)
    tn2 = pg.locator('#opRows [data-f="n"]').evaluate_all("els => els.map(x => x.value)")
    pg.click('[data-oe="ok"]'); pg.wait_for_timeout(150)
    check("표를 드래그(또는 칸 고르기)해서 옵션 패널 만들기", tbl_ok and tn2 == ["FlagName", "Operation", "Duration"], f"{tt},{tn},{tk},{tv},{td_},{tn2}")

    # 참조 시스템 🔗: 본문에 링크된 페이지를 한 번에 넣기
    lid = pg.evaluate("""(() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); const t = d.pages.find(p => p.id !== 'cm1' && !p.trashedAt);
      const p = d.pages.find(p => p.id === 'cm1'); p.html = (p.html || '') + `<p><a data-page="${t.id}" href="#/p/${t.id}" class="plink">x</a></p>`; p.links = [t.id]; p.refs = [];
      localStorage.setItem('wiki-v1', JSON.stringify(d)); return t.id; })()""")
    pg.goto(URL + "#/p/cm1"); pg.reload(); pg.wait_for_timeout(400)
    pg.click("#refLinks"); pg.wait_for_timeout(300); one = pg.locator("#refBox .rb-i a").count() == 1
    pg.click("#refLinks"); pg.wait_for_timeout(300); still = pg.locator("#refBox .rb-i a").count() == 1
    check("참조 시스템 🔗: 본문 링크 넣기·중복 안 넣음", one and still, f"{one},{still},{lid}")

    # 글 모양 본문: 목록 칸 안 제목을 본문으로 되돌리기 + 겹친 제목 껍데기 풀기
    pg.goto(URL + "#/"); pg.wait_for_timeout(150); pg.click("#createBtn"); pg.wait_for_timeout(250); pg.fill("#edTitle", "글 모양"); pg.click("#ed")
    out = pg.evaluate("""(() => { const ed = document.querySelector('#ed'); ed.innerHTML = '<ul><li><h3>가</h3></li><li><h3>나</h3></li></ul><p>끝</p>';
      const r = document.createRange(); r.selectNodeContents(ed.querySelector('ul')); getSelection().removeAllRanges(); getSelection().addRange(r);
      const b = document.querySelector('#blk'); b.value = 'p'; b.dispatchEvent(new Event('change')); const a = ed.innerHTML;
      const mk = (t, ...c) => { const e = document.createElement(t); e.append(...c); return e; };
      const box = mk('div', mk('h3', mk('p', mk('h2', mk('p', mk('ul', mk('li', '다'))))))); return [a, sanitize(box.innerHTML)]; })()""")
    check("글 모양 본문: 목록 안 제목 풀기·겹친 제목 정리", out[0] == "<ul><li>가</li><li>나</li></ul><p>끝</p>" and out[1] == "<ul><li>다</li></ul>", str(out))
    pg.click("#edCancel"); pg.wait_for_timeout(100)
    if pg.locator("#askOk").count(): pg.click("#askOk"); pg.wait_for_timeout(200)

    # 페이지 링크 글이 페이지 이름 따라가기 (직접 고친 글은 그대로)
    out = pg.evaluate("""(() => { const t = pages[0]; const d = document.createElement('div');
      d.innerHTML = `<p><a data-page="${t.id}" class="plink">옛이름</a><a data-page="${t.id}" class="plink" data-t="옛이름">옛이름</a><a data-page="${t.id}" class="plink" data-t="옛이름">고친 글</a></p>`;
      fixLinks(d); return [t.title || '제목 없음', ...[...d.querySelectorAll('a')].map(a => a.textContent)]; })()""")
    check("페이지 링크 글: 이름 바뀌면 따라감·고친 글은 유지", out[1] == out[0] and out[2] == out[0] and out[3] == "고친 글", str(out))

    # 페이지 트리 블록: 전체·이 페이지 아래, 저장 때 범위 유지
    out = pg.evaluate("""(() => { const t = pages.find(p => kids(p.id).length) || pages[0]; const all = ptreeHTML(null, null), sub = ptreeHTML(t.id, t.id);
      const sv = sanitize('<div class="ptree" data-scope="sub">x</div><div class="ptree" data-scope="evil">y</div>');
      return [all.includes('전체'), all.includes(pages[0].title || '제목 없음'), sub.includes('이 페이지 아래'), sv]; })()""")
    check("페이지 트리 블록: 전체·하위 그리기, 저장 정리", out[0] and out[1] and out[2] and out[3] == '<div class="ptree" data-scope="sub"></div><div class="ptree" data-scope="all"></div>', str(out))

    # 타임라인 편집 창: 막대 끌어 옮기기·다른 줄로 끌어 트랙 바꾸기 (편집 콜백 단위)
    out = pg.evaluate("""(() => { const d = { items: [{ id: 'x1', g: 'A', t: '1', n: 'a', s: 0, e: 1 }, { id: 'x2', g: 'B', t: '2', n: 'b', s: 1 }] }; let got = null;
      const v = document.createElement('div'); v.style.width = '900px'; document.body.appendChild(v);
      mountTline(v, d, { st: {}, edit: { change: (id, p) => got = [id, p], select(){}, toggle(){}, pick(){}, item(){}, empty(){}, track(){}, group(){} } });
      const b = v.querySelector('[data-ti="x1"]'), r = b.getBoundingClientRect(), row2 = v.querySelector('.tl-row[data-tr="1"]').getBoundingClientRect();
      const P = (t, x, y) => (t === 'pointerdown' ? b : window).dispatchEvent(new PointerEvent(t, { bubbles: true, clientX: x, clientY: y, button: 0 }));
      P('pointerdown', r.left + 30, r.top + 5); P('pointermove', r.left + 30 + 40, row2.top + 10); P('pointerup', r.left + 70, row2.top + 10); v.remove(); return got; })()""")
    out2 = pg.evaluate("""(() => { const d = cleanTline({ tracks: [{ g: '', t: '빈 트랙' }, { g: '', t: '빈 트랙' }], items: [{ id: 'y1', t: 'A', n: 'a', s: 0, e: 1 }] }); return [d.tracks.length, tlineTracks(d).tracks.map(t => t.name).join(',')]; })()""")
    check("타임라인: 빈 트랙 저장·순서", out2[0] == 1 and out2[1] == "빈 트랙,A", str(out2))
    check("타임라인 편집: 끌어서 옮기기·트랙 바꾸기", bool(out) and out[0] == "x1" and out[1]["s"] > 0 and out[1].get("t") == "2", str(out))

    # 수정 기록 비교: 바뀐 줄 색칠 (+/−)
    out = pg.evaluate("""(() => { const r = diffPages({ title: 'A', html: '<ul><li>가</li><li>나</li></ul>' }, { title: 'A', html: '<ul><li>가</li><li>나 고침</li><li>다</li></ul>' }); return [r.add, r.del, r.html.includes('<ins>고침</ins>')]; })()""")
    check("수정 기록 비교: 더한 줄·뺀 줄·낱말 색칠", out[0] == 2 and out[1] == 1 and out[2], str(out))

    # 라벨: 정리·모아보기 블록
    out = pg.evaluate("""(() => [cleanLabels([' 몽타주 ', '몽타주', 'Task,x', '']).join('|'), sanitize('<div class="lbox" data-labels="몽타주, Task">a</div>')])()""")
    check("라벨: 정리·모아보기 블록 저장", out[0] == "몽타주|Task x" and out[1] == '<div class="lbox" data-labels="몽타주,Task"></div>', str(out))

    # 맨 주소 자동 링크 + 한 줄짜리 유튜브 링크는 재생 화면(눌러야 재생) — 본문·댓글
    pg.evaluate("""() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); d.pages.push({id:'yt1',title:'유튜브',html:'<p>https://youtu.be/l9-DQkWFqDQ</p><p>참고 https://example.com/a. 끝</p><p>문장 속 <a href="https://www.youtube.com/watch?v=qgK8VIEq0eI">링크</a> 는 그대로</p>',parent:null,order:130,createdAt:1,updatedAt:1,createdBy:{email:'kim@x.com',name:'김기획'},updatedBy:{email:'kim@x.com',name:'김기획'},version:1});
      d.comments = (d.comments || []).concat([{id:'yc1',pageId:'yt1',html:'<p>https://youtu.be/qgK8VIEq0eI<br>https://youtu.be/btCNEwqJHw8?t=1m5s</p>',text:'',at:Date.now(),by:{email:'kim@x.com',name:'김기획'}}]); localStorage.setItem('wiki-v1', JSON.stringify(d)); }""")
    pg.goto(URL + "#/"); pg.reload(); pg.wait_for_timeout(500); pg.goto(URL + "#/p/yt1"); pg.wait_for_timeout(700)
    n_doc = pg.locator("#pDoc .yt").count(); lk = pg.locator('#pDoc a[href="https://example.com/a"]').count(); n_c = pg.locator("#cmtList .yt").count()
    pg.locator("#pDoc .yt").first.click(); pg.wait_for_timeout(200)
    src = pg.locator("#pDoc .yt iframe").get_attribute("src") or ""
    st = pg.locator("#cmtList .yt").nth(1).get_attribute("data-st") if n_c > 1 else ""
    check("주소 자동 링크·유튜브 재생 화면(본문·댓글)", n_doc == 1 and lk == 1 and n_c == 2 and "youtube-nocookie.com/embed/l9-DQkWFqDQ" in src and st == "65", f"{n_doc},{lk},{n_c},{src},{st}")

    # 🔒 나만 보기: 버튼 → 하위까지·수정 기록·댓글에 priv, 새 하위 페이지도 priv, 트리 자물쇠, 풀기
    pg.evaluate("""() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); const by = {email:'kim@x.com',name:'김기획'};
      d.pages.push({id:'pv1',title:'비밀',html:'<p>a</p>',parent:null,order:140,createdAt:1,updatedAt:1,createdBy:by,updatedBy:by,version:2}, {id:'pv2',title:'비밀 하위',html:'<p>b</p>',parent:'pv1',order:0,createdAt:1,updatedAt:1,createdBy:by,updatedBy:by,version:1});
      d.history.push({id:'ph1',pageId:'pv1',title:'비밀',html:'<p>old</p>',version:1,at:1,by}); d.comments.push({id:'pc1',pageId:'pv2',html:'<p>c</p>',text:'c',at:2,by}); localStorage.setItem('wiki-v1', JSON.stringify(d)); }""")
    pg.goto(URL + "#/"); pg.reload(); pg.wait_for_timeout(500); pg.goto(URL + "#/p/pv1"); pg.wait_for_timeout(400)
    pg.click("#pMore"); pg.wait_for_timeout(150); pg.locator(".menu button", has_text="나만 보기").click(); pg.wait_for_timeout(150); pg.click("#askOk"); pg.wait_for_timeout(400)
    st = pg.evaluate("""() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); const g = (a, id) => (a.find(x => x.id === id) || {}).priv; return [g(d.pages,'pv1'), g(d.pages,'pv2'), g(d.history,'ph1'), g(d.comments,'pc1')]; }""")
    bar = pg.locator(".privbar").count(); lock = pg.locator('.trow[data-row="pv1"] .tlock').count(); pg.click("#pMore"); pg.wait_for_timeout(150); btn = pg.locator(".menu").inner_text(); pg.keyboard.press("Escape"); pg.evaluate("closeMenus()")
    pg.goto(URL + "#/new/pv2"); pg.wait_for_timeout(300); pg.fill("#edTitle", "비밀 손주"); pg.click("#ed"); type_ko(pg, "x"); pg.click("#edSave"); pg.wait_for_timeout(500)
    kid = pg.evaluate("() => (JSON.parse(localStorage.getItem('wiki-v1')).pages.find(p => p.title === '비밀 손주') || {}).priv")
    pg.goto(URL + "#/p/pv2"); pg.wait_for_timeout(300); pg.click("#pMore"); pg.wait_for_timeout(150); pg.locator(".menu button", has_text="나만 보기").click(); pg.wait_for_timeout(200); blocked = pg.locator("#askOk").count() == 0
    pg.goto(URL + "#/p/pv1"); pg.wait_for_timeout(300); pg.click("#pMore"); pg.wait_for_timeout(150); pg.locator(".menu button", has_text="나만 보기").click(); pg.wait_for_timeout(150); pg.click("#askOk"); pg.wait_for_timeout(400)
    off = pg.evaluate("() => JSON.parse(localStorage.getItem('wiki-v1')).pages.filter(p => ['pv1','pv2'].includes(p.id) || p.title === '비밀 손주').map(p => p.priv)")
    check("🔒 나만 보기: 하위·기록·댓글까지 표시, 새 하위도 잠김, 풀기", st == [True, True, True, True] and bar == 1 and lock == 1 and "나만 보기 풀기" in btn and kid is True and blocked and off == [False, False, False], f"{st},{bar},{lock},{btn},{kid},{blocked},{off}")

    # 🚫 연결 보기에서 빼기: ⋯ 메뉴로 빼면 그림에서 빠지고 아래 '빼 둔 페이지'에 모임, '빼 둔 것도 보기', 이름표 눌러 다시 넣기
    pg.evaluate("""() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); const by = {email:'kim@x.com',name:'김기획'};
      const mk = (id, t, links) => ({id, title:t, html:'<p>x</p>', links, parent:null, order:150, createdAt:1, updatedAt:1, createdBy:by, updatedBy:by, version:1});
      d.pages.push(mk('lmA','중심',['lmB','lmC']), mk('lmB','이웃',[]), mk('lmC','용어집',[])); localStorage.setItem('wiki-v1', JSON.stringify(d)); }""")
    pg.goto(URL + "#/"); pg.reload(); pg.wait_for_timeout(500); pg.goto(URL + "#/p/lmC"); pg.wait_for_timeout(300)
    pg.click("#pMore"); pg.wait_for_timeout(150); pg.locator(".menu button", has_text="연결 보기에서 빼기").click(); pg.wait_for_timeout(300)
    pg.goto(URL + "#/p/lmA"); pg.wait_for_timeout(300); pg.click("#pMap"); pg.wait_for_timeout(400)
    names = pg.locator("#lmBox .fc-node").all_inner_texts(); chip = pg.locator("#lmEx2 .lm-chip").all_inner_texts()
    pg.check("#lmEx"); pg.wait_for_timeout(300); n_all = pg.locator("#lmBox .fc-node").count(); grey = pg.locator('#lmBox .fc-node.c-grey').count(); pg.uncheck("#lmEx"); pg.wait_for_timeout(200)
    pg.locator("#lmEx2 .lm-chip").first.click(); pg.wait_for_timeout(400); names2 = pg.locator("#lmBox .fc-node").count(); chip2 = pg.locator("#lmEx2 .lm-chip").count()
    pg.evaluate("closeModal()"); pg.wait_for_timeout(150)
    check("연결 보기에서 빼기·빼 둔 페이지 칸·다시 넣기", not any("용어집" in x for x in names) and len(names) == 2 and any("용어집" in x for x in chip) and n_all == 3 and grey == 1 and names2 == 3 and chip2 == 0, f"{names},{chip},{n_all},{grey},{names2},{chip2}")

    # 수정 기록 '전체 보기'에서 바뀐 곳 표시 (새로 생김·고침·지움)
    pg.evaluate("""() => { const d = JSON.parse(localStorage.getItem('wiki-v1')); const by = {email:'kim@x.com',name:'김기획'};
      d.pages.push({id:'hv1',title:'기록',html:'<ul><li>공격할 때 몬스터가 가드</li></ul><p>그대로</p><p>새 줄</p>',parent:null,order:160,createdAt:1,updatedAt:2,createdBy:by,updatedBy:by,version:2,priv:false});
      d.history.push({id:'hvh',pageId:'hv1',title:'기록',html:'<ul><li>공격할 때 가드</li><li>지운 줄</li></ul><p>그대로</p>',version:1,at:1,by,priv:false}); localStorage.setItem('wiki-v1', JSON.stringify(d)); }""")
    pg.goto(URL + "#/"); pg.reload(); pg.wait_for_timeout(500); pg.goto(URL + "#/p/hv1"); pg.wait_for_timeout(300)
    pg.evaluate("showHistory('hv1')"); pg.wait_for_timeout(500); pg.locator('[data-hm="full"]').click(); pg.wait_for_timeout(300)
    hv = [pg.locator("#hv .hv-add").count(), pg.locator("#hv .hv-chg").count(), pg.locator("#hv .hv-del").count(), pg.locator("#hv .hv-old").count()]
    pg.evaluate("closeModal()"); pg.wait_for_timeout(150)
    check("수정 기록 전체 보기에 바뀐 곳 색 표시", hv == [1, 1, 1, 1], str(hv))

    check("자바스크립트 오류 없음", not errs, "; ".join(errs[:3]))
    b.close()
srv.shutdown()
print("OK" if not fails else f"{len(fails)} FAIL")
sys.exit(1 if fails else 0)
