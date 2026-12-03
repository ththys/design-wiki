# 디자인 위키 — 인수인계 (다른 LLM·새 세션용)

이 문서만 읽고 이어서 작업할 수 있게 썼습니다. 작성: 2026-11-27, 기준 커밋 `ec0602c` (main, 배포 완료).
그 뒤 바뀐 것은 `git log ec0602c..HEAD`로 보세요.

---

## 1. 한 줄 요약

게임 **전투 기획자(사용자, 관리자)** 와 팀원이 같이 쓰는 **컨플루언스 비슷한 위키**. 빌드 없는 HTML 한 파일 + Firebase(Firestore·Auth) + Cloudinary.

- 사이트: https://ththys.github.io/design-wiki/ (GitHub Pages, `main` 브랜치 루트, `.nojekyll`)
- 저장소: https://github.com/ththys/design-wiki — **공개 저장소**. 이메일·실명·비밀번호를 커밋하지 말 것
- Firebase 프로젝트: `monster-ref` (사용자의 다른 앱 "레퍼런스 아카이브" https://github.com/ththys/monster-ref 와 **같은 프로젝트를 공유**, 컬렉션 이름만 `wiki_` 로 분리)
- Cloudinary: cloud `evqhgyll`, preset `monster_ref` (Unsigned), 위키 업로드는 `wiki` 폴더

## 2. 사용자와 소통하는 방식

- 한국어, 짧은 반말 요청("해줘", "이거 왜 이래")이 많음. 답은 **쉬운 한국어, 기술 용어 없이**.
- 콘솔 작업처럼 사용자가 직접 해야 하는 일은 **붙여 넣을 내용을 통째로** 준다. 사용자가 "나 못 넣겠다, 통째로 줘"라고 한 적 있음 → 일부만 끼워 넣으라고 하지 말 것.
- 바뀐 점을 알릴 때 **Ctrl+Shift+R(강력 새로고침)** 안내.

## 3. 실행·테스트·배포

| 할 일 | 명령 |
|---|---|
| 로컬로 보기 | `python3 -m http.server` 후 `http://localhost:8000/index.html?local` (`?local` = 클라우드 없이 이 브라우저에만 저장) |
| 문법 확인 | `node -e "const s=require('fs').readFileSync('index.html','utf8');[...s.matchAll(/<script>([\s\S]*?)<\/script>/g)].forEach(x=>new Function(x[1]));console.log('ok')"` |
| 스모크 테스트 | `python3 tests/smoke_test.py` (Playwright + Chromium 필요, 51개 항목, 로컬 모드. 마지막 줄 `OK`) |
| 배포 | `git push` → GitHub Pages가 자동 배포. 확인: `gh api "repos/ththys/design-wiki/actions/runs?per_page=1" --jq '.workflow_runs[0]\|.head_sha+" "+.status+" "+(.conclusion//"")'` |

- 커밋 메시지: 한국어 한 줄로 무엇이 바뀌었는지.
- 환경 변수 없음. 설정은 `config.js` (`window.WIKI_CONFIG`).

## 4. 파일 구조

| 파일 | 내용 |
|---|---|
| `index.html` | 앱 전체 (약 1,200줄, CSS+JS 한 파일). 외부 로드: Google Fonts, Firebase compat SDK 10.12.2(gstatic) |
| `config.js` | `spaceName`, `firebase`(웹 설정, 공개돼도 되는 값), `cloudinary[]`(새 업로드는 마지막 계정), `notify.emailjs`(비어 있음 — 안 씀) |
| `firestore.rules.wiki.txt` | 위키 부분 규칙 **견본** (관리자 이메일은 `me@example.com` 자리표시자). 실제 규칙은 Firebase 콘솔에 있음 |
| `tests/smoke_test.py` | Playwright 스모크 테스트 |
| `README.md` | 짧은 소개 |

## 5. 동작 구조

### 저장 모드
- `config.js`에 Firebase가 있고 주소에 `?local`이 없으면 **클라우드**, 아니면 **로컬**(localStorage `wiki-v1` = `{pages, history, comments}`).
- 코드의 `store` 객체가 두 모드를 같은 모양으로 감쌈 (`savePage`, `batchPages`, `deletePages`, `addHistory`, `history`, `comments`, `addComment`, `delComment`). 클라우드에서 페이지는 `onSnapshot`으로 **전부** 받아 `pages` 배열에 둠.

### 로그인·권한 (클라우드)
- 로그인 안 함 → 로그인 화면(`showGate`). 탭 2개: **로그인**(구글 / 이메일·비밀번호), **가입 요청**(이름·이메일·비밀번호로 계정 만들기, 또는 구글 계정으로 요청).
- 로그인했는데 `wiki_pages` 읽기가 권한 오류 → **승인 대기 화면**(`showPending`). 요청이 없으면 "가입 요청 보내기" 버튼.
- **관리자**: Firestore 규칙의 `isAdmin()` 이메일 목록(콘솔에만 있음, 사용자의 구글 계정 하나). 관리자는 가입 없이 바로 들어옴.
- **팀원**: 관리자가 위키 **팀원 관리** 화면(`#/members`)에서 **승인** → `wiki_members/{소문자 이메일}` 문서 생성 → 규칙 `isWikiTeam()`이 통과.
- 관리자인지는 앱이 `wiki_requests`를 구독해 보고 판단(읽히면 관리자) → 왼쪽 메뉴에 "팀원 관리"와 빨간 요청 개수 표시.
- **가입 요청은 하루 3개까지**(`DAY_MAX`): `wiki_meta/signup {day, count}`를 트랜잭션으로 올림. 넘으면 만든 계정을 지우고 "오늘 가입 요청이 가득 찼어요" 표시.
- **가입 막기**: 팀원 관리 맨 위 토글 → `wiki_meta/settings {signupClosed}`. 막혀 있으면 가입 탭에 안내만 보이고, 규칙(`wikiSignupOpen()`)도 요청 생성을 거절.
- 이메일 인증 단계 **없음**(관리자 승인만으로 충분하다고 사용자가 정함). 관리자 알림 메일 **없음**.

### Firestore 데이터 (모두 `monster-ref` 프로젝트)
| 위치 | 필드 |
|---|---|
| `wiki_pages/{id}` | `title, html(정리된 HTML), text(검색용 글자, 2만 자까지), parent(id\|null), order(숫자), links[](본문 속 [[링크]] 페이지 id), createdAt, createdBy{email,name}, updatedAt, updatedBy{email,name}, version`, trashedAt·trashedBy·trashGroup(휴지통, 없으면 null)` |
| `wiki_history/{자동}` | `pageId, title, html, version, at, by` — 저장할 때마다 **이전** 내용을 남김 |
| `wiki_comments/{자동}` | `pageId, html(서식 댓글, 없으면 옛 댓글이라 text만), text(글자), at, by{email,name}, parent(답글이면 원 댓글 id), editedAt, re{"👍":[{e,n}]}(반응)` |
| `wiki_notes/{자동}` | 알림: `to(소문자 이메일), from{email,name}, kind(mc 댓글 멘션·mp 페이지 멘션·rp 답글·cm 내 페이지에 댓글), pageId, cid, title, text, at, read`. 읽은 지 30일 지나면 받는 사람 화면이 지움 |
| `wiki_meta/people` | `{소문자 이메일: {name, at}}` — 로그인할 때 자기 이름을 올림. @멘션 사람 목록 |
| `wiki_members/{email}` | `name, at, by` (승인된 팀원) |
| `wiki_requests/{uid}` | `email, name, at, verified(지금은 안 씀), provider` |
| `wiki_meta/signup` | `day("YYYY-MM-DD"), count` |
| `wiki_meta/settings` | `signupClosed, quickLinks[](오른쪽 위 바로가기 페이지 id), at, by` — 관리자만 씀, 누구나 읽음 |

- 히스토리·댓글은 `where("pageId","==",id)`만 쓰고 정렬은 브라우저에서 함 → **복합 색인 필요 없음**. `orderBy`를 추가하면 색인을 만들어야 하니 주의.

### 브라우저 저장 키
`wiki-v1`(로컬 모드 데이터), `wiki-open`(트리에서 펼친 페이지), `wiki-theme`(테마: auto·light·paper·mint·dark·night·forest·grape — `html[data-theme]`, 어두운 계열은 `html[data-tone="dark"]`. 어두운 테마 전용 CSS는 data-tone으로 쓸 것), `wiki-width`(본문 너비 n 800·w 1200·x 1600·f 전체, 예전 `wiki-full`도 읽음), `wiki-sidew`(왼쪽 메뉴 너비, 끌어서 조절), `wiki-draft:<페이지id>`(편집 임시 저장), `wiki-side`(왼쪽 메뉴 접힘)

### 본문 HTML
- 저장·보기·붙여 넣기 모두 `sanitize()`를 거침. 허용 태그: `P H1~H6 B I U S SUB SUP MARK A UL OL LI BLOCKQUOTE PRE CODE HR BR TABLE THEAD TBODY TR TH TD FIGURE FIGCAPTION IMG VIDEO DIV` + `TIME.date`, `SPAN.status`. 글 속 `\u200b`(커서 빼기용)는 저장할 때 지움.
- 특별한 모양: 패널 `div.panel.(info|note|warn|ok|err)`, 할 일 `ul.check > li(.done)`, 페이지 링크 `a.plink[data-page=id]`, 그림 크기 `figure.w-s|w-m`. 이미지·영상 주소는 `https://` 또는 `data:image/`만.
- **연결 보기** (페이지 위 `🕸 연결` → `openLinkMap()`): 페이지 `links`(본문 링크·불러오기·차트 링크)와 그 반대(링크해 온 곳), 위·하위 페이지로 그래프를 만들어 `mountFlow()`로 그림. 1단계는 ‘링크해 온 곳 | 이 페이지 | 링크한 곳’ 3열, 2단계는 자동 배치, 최대 60개. 두 번 누르면 그 페이지로.
- **옵션 패널** `div.opts[data-opts]` = `{title, rows:[{n 이름, t text|num|check|enum|head, v 값(check는 true/false), d 설명}]}` — 설정 창 예시를 그려 주는 블록(`/options`). `mountOpts()`가 그림, 설명 있는 줄은 마우스 올리면/누르면 아래 줄로 보임. 편집 `openOptsEditor()`(표, 엑셀 붙여 넣기: 이름·값·설명, 값 모양으로 칸 종류 추측).
- **글 사이 이미지** `span.ifig.w-s|w-m|w-l > img` — 글이 있는 줄에서 이미지를 넣으면 그 자리에 글자처럼 들어감(`inlineSpot()`), 빈 줄이면 예전처럼 `figure`. 그림 막대 ‘한 줄 차지 ↔ 글 사이로’(`toggleInline`). 표 칸에서는 비어 있어도 칸 안에 넣음. 이미지를 누르면 오른쪽 아래 파란 모서리(`.figrz`)를 끌어 크기 조절 → `img[width]`로 저장(16~2400).
- **나란히 놓기** `div.cols.c2.fit` — 칸 넓이가 내용 크기대로(`/side`). `insertBlock()`은 이제 `blockInBox()`로 나란히 칸·접기 속·패널 안에 그대로 넣음.
- **오른쪽 위 바로가기**: 관리자가 페이지 ⋯ 메뉴 ‘오른쪽 위 바로가기에 넣기’로 고른 페이지(최대 6개)가 🔔 왼쪽에 제목 링크로 보임. `wiki_meta/settings.quickLinks`(로컬 `wiki-qlinks`). 우클릭: 새 탭·순서·빼기. (용어 설명집 옆 패널은 사용자가 원치 않아 없앰)
- **목록·들여쓰기 키** (`listKeys()`, 페이지·댓글 공용): Tab=목록 항목 한 칸 들여쓰기(앞 항목 아래 하위 목록) / 보통 줄 `in-1~6` / 표 다음 칸(끝이면 줄 추가), Shift+Tab=반대(맨 바깥이면 그 자리 보통 줄), 항목 맨 앞 Backspace=글머리만 없애고 그 자리에 보통 줄(`liftLi(li,true)`, `in-1`로 글자 위치 유지; 하위 항목은 한 칸 바깥으로), 빈 항목 Enter=내어쓰기·목록 끝내기.
- **되돌리기**: 브라우저 기본 되돌리기를 안 씀. 편집기(페이지·댓글 상자)마다 `ed.__u` 기록, `snapNow()`=바꾸기 직전 상태 저장, `doUndo()`. 글자 입력은 `beforeinput`에서 0.8초 덩어리로 기록. **DOM을 직접 바꾸는 새 기능을 넣으면 그 앞에 `snapNow()`를 꼭 부를 것**(안 그러면 Ctrl+Z로 안 돌아감). 키: Ctrl+Z·Alt+Z 되돌리기, Ctrl+Y·Ctrl+Shift+Z 다시.
- 도구 막대 메뉴(패널·더 넣기)는 `showMenu`로 여는데, 문서 클릭이 메뉴를 닫으므로 여는 단추는 닫기 예외 목록(`[data-act]`, `[data-r]` 등)에 있어야 함.
- **할 일 기한**: `ul.check>li` 안의 `time.date`는 `markDue()`가 지난 날짜=`.late`(빨강), 오늘=`.today`(노랑), 끝낸 일=`.doneD`(회색 줄)로 칠함(저장 안 되는 보기용 클래스). 줄 **중간**에서 `[] ` 쳐도 그 줄 전체가 할 일이 됨(`blockAuto`).
- **댓글**: `richBox()` = 서식 댓글 상자(페이지 편집기와 같은 빠른 입력 `richInput()`, 위쪽 작은 도구 막대). 포커스하면 전역 `ed`를 그 상자로 바꿔서 공용 함수(날짜·멘션·선택기)를 그대로 씀(페이지 편집 중이 아닐 때만). 답글 한 단계, 편집(본인), 반응 6개, 할 일 체크는 보기에서 바로 저장, 댓글 링크. @멘션 = `span.mention[data-email]`, 사람 목록은 `people()`. 상단 🔔 = `wiki_notes` 실시간 구독.
- **차트 블록** (본문에 JSON을 속성으로 저장, 보기 때 그림):
  - 플로우차트 `div.flow[data-flow]` = `{dir:"h"|"v", title, lanes[], nodes:[{id,t,s(모양 proc|start|dec|io|sub|doc|note),sub,d,note,tags[],c(색),lp(페이지id)|lu(주소),col(단계 1~),ord}], edges:[{a,b,l(글자),st:"dash",c}]}`. `cleanFlow()`로 정리, `layoutFlow()`가 자동 배치(가장 긴 경로로 단계, 무게중심으로 줄 순서, 뒤로 가는 선은 DFS로 찾아 아래/오른쪽으로 돌려 그림), `mountFlow()`가 그림(보기: 마우스 오버 설명·눌러서 고정·경로 강조·설명 모두 보기·확대·크게 보기 / 편집: 점 끌어 연결). 편집기 `openFlowEditor()`(Tab 다음 상자, 글로 한꺼번에 넣기 `A -> B : 글자`, `-.->` 점선, `{판단}`, `(시작)`).
  - 간트 `div.gantt[data-gantt]` = `{title, items:[{id,g(구분),n,s,e(YYYY-MM-DD),o(담당),p(진행%),c,ms(마일스톤),note,lp|lu}]}`. `mountGantt()`, 편집기 `openGanttEditor()`(표 입력, 엑셀 붙여 넣기: 구분·이름·시작·끝·담당).
  - 검색 글자(`plainOf`)·링크한 곳(`linksOf`)에 차트 안 글자·링크도 들어감. 편집 창은 `.modal.lock`이라 Esc·바깥 누르기로 안 닫힘.
- 컨플루언스식 요소: 상태 `span.status.(grey|blue|green|yellow|red|purple)`, 날짜 `time.date[datetime=YYYY-MM-DD]`, 결정 `ul.decision>li`, 접기 `div.expand>p.xtitle+div.xbody`(보기에서 `.open` 토글), 단 `div.cols.c2|c3>div.col`, 목차 `div.toc`(빈 상자, 보기 때 `renderExtras()`가 채움), 페이지 불러오기 `div.include[data-page]`(빈 상자, 보기 때 채움, 한 단계만), 정렬 `p/h*.al-c|al-r`. 편집기에서는 `prepEditor()`가 상자들을 `contenteditable=false`로 바꿈.

## 6. 화면 (주소 해시)

| 주소 | 화면 | 사용자가 부르는 이름 |
|---|---|---|
| `#/` | 개요: 소개·통계·최근 수정 10개·최상위 페이지 | 홈, 개요 |
| `#/p/<id>` | 페이지 보기: 경로·제목·작성자·본문·하위 페이지·"이 페이지를 링크한 곳"·댓글 | 페이지 |
| `#/p/<id>/c/<댓글id>` | 페이지 보기 + 그 댓글로 이동·반짝 (댓글 링크·알림에서) | 댓글 링크 |
| `#/p/<id>/edit` | 편집 (위쪽 도구 막대, 제목 칸, 본문) | 편집, 글쓰기 |
| `#/new` / `#/new/<부모id>` | 새 페이지 (부모 아래). 상단 **+ 만들기**는 페이지를 열어 둔 상태면 그 페이지의 **하위**로 만듦 | 만들기 |
| `#/recent` | 최근 수정 100개 | 최근 수정 |
| `#/search/<검색어>` | 검색 결과 | 검색 |
| `#/trash` | 휴지통: 지운 페이지(하위 포함 묶음) 보기·되살리기·영구 삭제. 7일 지나면 누가 위키를 열 때 `purgeOld()`가 영구 삭제 | 휴지통 |
| `#/members` | 팀원 관리 (관리자만): 가입 막기 토글, 가입 요청 승인/거절, 팀원 내보내기 | 팀원 관리 |

- 왼쪽 **페이지 트리**: 펼치기/접기, 끌어 놓기(상자 가운데=그 아래로, 위·아래 가장자리=앞뒤 순서, 빈 곳=최상위, 자기 하위로는 막힘, 알림에서 되돌리기), 우클릭·⋯ 메뉴(열기·편집·하위 만들기·복제·링크 복사·위로·아래로·최상위로·삭제).
- **편집기**(`contenteditable`): 컨플루언스와 같은 입력·키 (전체 목록은 `showKeys()` 단축키 창 = `?`, `Ctrl+/`, 상단 ⌨). 줄 맨 앞 `# ~ ###### * - 1. > ``` --- [] <>` + 띄어쓰기, 글 중간 `**굵게** *기울임* ~~취소~~ \`코드\` [제목](주소)`, `//` 날짜, `:` 이모지, `/` 넣기 메뉴(`/expand /status /date /decision /toc /layout /include` 등), `[[` 페이지 링크(우리만). 빠른 서식은 **keydown이 아니라 input 이벤트**에서 처리(한글 입력기 때문) — `blockAuto()`, `inlineAuto()`. 자동 서식 직후 Ctrl+Z는 `autoUndo`로 되돌림. 편집 단축키는 `editKeys()`(e.code 기준). 4초마다 임시 저장, Ctrl+S 저장, Ctrl+Enter 게시.
- 전역 단축키(`wireKeys()`): `E` 편집, `/`·Alt+Shift+Z 검색, `C`·Win+Alt+C 새 페이지, `[`·Ctrl+[ 왼쪽 메뉴 접기(`wiki-side`), `?` 단축키 창, Ctrl+Alt+H 홈, Ctrl+Alt+G 최근, Ctrl+Alt+C 댓글, Ctrl+Alt+S 링크 복사, G→R / G→D.
- 보기 화면에서 할 일 체크박스를 누르면 편집 없이 바로 저장.
- 남이 편집 중에 먼저 저장했으면 덮어쓰기 전에 묻기(이전 버전은 기록에 남음).
- 다크/라이트 전환 버튼(상단 오른쪽).

## 7. 사용자가 정한 규칙 (뒤집지 말 것)

1. **주소는 ththys.github.io/design-wiki/** 로 따로 둔다 (아카이브 안 하위 폴더 방식은 거절).
2. **화면 배치는 아틀라시안 컨플루언스와 비슷하게** (상단 바·왼쪽 공간/트리·가운데 본문). 단, 아틀라시안 로고·이름은 쓰지 않는다.
3. **여러 팀원이 같이 쓴다.** 팀원은 **스스로 가입 요청**하고, **관리자가 위키 안에서 승인**한다 (규칙에 이메일을 하나씩 적는 방식에서 바뀜).
4. **관리자 알림 메일은 안 보낸다** — 사용자가 "위키에서 내가 수락 누르는 게 낫다"고 함. EmailJS 코드는 남아 있지만 설정을 비워 둠.
5. **이메일 인증 단계는 없앤다** — 인증 메일이 안 와서 막혔고, 관리자 승인이면 충분하다고 판단.
6. **가입 요청은 하루 3개까지**, 넘으면 "가입 막혔다"고 보여 준다.
7. **관리자가 가입 자체를 막을 수 있는 버튼**을 팀원 관리에 둔다.
8. **데이터는 아카이브와 같은 Firebase·Cloudinary**를 쓰되 컬렉션은 `wiki_`로 분리.
9. 공개 저장소이므로 **관리자 이메일은 저장소에 넣지 않는다** (콘솔 규칙에만).
10. 무료로 운영 (Firebase Spark, Cloudinary Free, GitHub Pages).

## 8. Firestore 규칙 다룰 때 (중요)

- 규칙은 **아카이브와 위키가 한 파일**을 같이 씀. 사용자에게 줄 때는 **아카이브 부분(monsters·portfolio·site)까지 포함한 전체**를 줘야 한다. 위키 부분만 주면 사용자가 합치기 어려워 함.
- 관리자 이메일 목록은 `isAdmin()` 하나로 **아카이브·위키 공통**. 실제 이메일은 사용자가 대화에서 알려 줌 — 저장소엔 적지 말고, 필요하면 사용자에게 다시 물을 것.
- Firestore 규칙에서 `조건 ? a : b` 삼항식을 썼다가 게시가 안 됐을 가능성이 있었음 → `||`, `&&`로만 쓴다.
- 최신 전체 규칙의 위키 부분 = `firestore.rules.wiki.txt`(관리자 이메일만 자리표시자). 아카이브 부분은 아래와 같음:
  ```
  match /monsters/{id}  { allow read, write: if isAdmin(); }
  match /portfolio/{id} { allow read: if resource.data.published == true || isAdmin(); allow write: if isAdmin(); }
  match /site/{id}      { allow read: if true; allow write: if isAdmin(); }
  ```

## 9. 지금 상태와 다음 할 일

- 마지막으로 사용자에게 **새 전체 규칙(가입 막기 + 이메일 인증 제거 반영)** 을 줬고, 게시했다는 답은 아직 못 받음.
- 팀원 "이영호"님의 가입 요청이 팀원 관리에 1건 떠 있음. 사용자가 승인 버튼이 반응 없다고 해서 고쳤고(브라우저 `confirm()` → 화면 안 창), 승인 성공 여부는 확인 못 받음.

**다음 순서**
1. 사용자에게 규칙을 게시했는지, 이영호님 승인·입장이 됐는지 확인.
2. 안 되면: 규칙 화면 캡처를 받아 확인 → 팀원 관리에서 승인 시 뜨는 오류 문구 확인.
3. 그 뒤로는 사용자의 새 요청을 받음.

## 10. 사용자에게 먼저 물어볼 것

- 최신 규칙을 게시했는지 (아니면 승인·가입 막기 모두 안 됨).
- 아카이브에 이메일·비밀번호로 로그인하던 **두 번째 관리자 이메일**이 있는지 — 예전 규칙엔 관리자 이메일이 2개였는데, 지금 준 규칙엔 사용자 구글 계정 1개만 있음. 회사에서 아카이브 로그인이 막혔다면 이게 원인.
- 위키 이름 "디자인 위키"를 그대로 쓸지.

## 11. 검수가 더 필요한 것

**실제 서비스로 확인 안 된 것** (테스트는 전부 로컬 모드)
- [ ] 최신 규칙 게시 후 관리자 바로 입장
- [ ] 가입 요청 → 승인 → 팀원 입장 전체 흐름
- [ ] 하루 3개 제한(`wiki_meta/signup` 트랜잭션)과 넘었을 때 계정 지우기
- [ ] 가입 막기 토글과 막혔을 때 가입 탭 안내
- [ ] 클라우드에서 수정 기록·댓글 불러오기·삭제(본인 댓글만)
- [ ] Cloudinary 이미지·영상 업로드 (위키에서 한 번도 안 해 봄)
- [ ] 회사망에서 이메일 로그인

**알려진 한계·정리하면 좋은 것**
- [ ] 페이지를 영구 삭제해도 그 페이지의 `wiki_history`·`wiki_comments`는 남음(고아 문서). 지우려면 규칙에 history·comments delete 권한을 더해야 해서 보류
- 삭제는 휴지통 방식: `pages`=휴지통 아닌 것만, `allPages`=전부. 화면 코드는 `pages`만 쓰면 됨
- [ ] 페이지 본문을 전부 실시간으로 받음 → 페이지가 수백 개·본문이 크면 느려질 수 있음
- [ ] 수정 기록이 끝없이 쌓임(개수 제한 없음)
- [ ] `wiki_meta/signup` 숫자는 로그인한 누구나 올릴 수 있어, 장난으로 그날 가입을 막을 수 있음
- [ ] 안 쓰는 코드: `notifyAdmin()`과 `config.js`의 `notify.emailjs`(메일 안 쓰기로 함), `wiki_requests.verified` 갱신 코드(인증 단계 없앰), `route()` 안의 빈 `if (editing && !force) {}`
- [ ] 페이지 권한(일부 페이지만 보기 제한), 라벨, 첨부 파일(이미지 외), 템플릿, @멘션은 없음

## 12. 실수했던 곳

- 저장소 생성·Pages 켜기 API는 이 환경에서 막혀 있었음 → 사용자가 직접 만들고 Settings → Pages에서 켬. (사용자가 `settings/page`로 잘못 들어가 404를 본 적 있음 → 정확한 주소 `…/settings/pages`)
- `contenteditable`에서 Enter 후 새 줄이 `<div>`로 생겨 빠른 서식이 안 먹음 → `defaultParagraphSeparator`를 `p`로.
- 브라우저 `confirm()`·`prompt()`가 사용자 브라우저에서 막혀 있음 → 승인 버튼, 편집 중 로고·만들기(이동이 조용히 취소됨), 링크·그림 설명 입력이 안 됐음. 전부 화면 안 창(`askModal()`, `askText()`, `modal()`)으로 바꿈. **`confirm()`·`prompt()`·`alert()`는 절대 쓰지 말 것.**
- 가입 도중 실패하면 Auth 계정만 남는 문제 → 실패 시 `user.delete()`, 다시 시도 가능.
- 처음 가입 흐름 중 일부 경로는 인증 메일을 안 보내 팀원이 막힘 → 인증 단계 자체를 없앰.

## 13. 작업 히스토리 (2026-11-27, 커밋 7개)

1. 첫 버전: 트리·편집기·검색·최근 수정·수정 기록·댓글·페이지 링크 (`63b68ca`)
2. 가입 요청·관리자 승인·하루 3명 제한·EmailJS 알림·팀원 관리 (`81571fd`)
3. 가입 실패 이유 표시, 실패한 계정 지우기 (`2595e13`)
4. 승인·거절·내보내기 확인을 화면 안 창으로 (`2e432b1`)
5. 안내 문구: 메일 대신 위키에서 승인 (`8784245`)
6. 가입 막기/다시 받기 (`602858f`)
7. 이메일 인증 단계 없앰 (`ec0602c`)

---

항목을 끝내면 체크하고, 다 끝나면 이 파일을 지운다. 계속 지킬 내용(1~8절)은 `CLAUDE.md`(또는 그 도구의 규칙 파일)로 옮긴다.

### 행간 · 웹에서 끌어온 이미지 (최근)
- 툴바 `#lhSel`: 고른 줄(P/H/LI)에 `lh-1`(좁게 1.35) / 기본 1.75 / `lh-3`(넓게 2.1) / `lh-4`(아주 넓게 2.6). `setLineHeight`, `blocksInSel`. sanitize가 P/H/LI의 `lh-[134]` 유지. snapNow로 되돌리기 가능.
- 다른 탭·사이트에서 끌어온 맨 `<img>`: `wrapStrayMedia`가 `span.ifig`(줄·표 칸 안) 또는 `figure`로 감쌈 → 크기 제한·편집 막대·드래그 크기 조절. drop(파일 아님)·붙여넣기·클릭·prepEditor에서 호출. CSS `.doc img,.doc video{max-width:100%}`.
- 옵션 패널·플로우·간트 블록 위 `⠿ 옮기기`(`startBlockDrag`): 끌어서 표 칸 안이나 줄 사이로 옮김. 되돌리기 가능.
- 정보 패널: 비었으면 Backspace/Delete로 지워짐, 맨 앞 Backspace는 패널만 풀림 (`panelKeys`).
- 옵션 설명은 줄 아래로 펼치지 않고 떠 있는 메모 상자 `#optTip` (누르면 고정, 바깥 누르면 닫힘).
- `---`/`***` 치고 Enter → 구분선.
- 블록 사이 빈 틈(표 바로 위 등)에 커서가 있어도 `gapCaret`가 빈 줄을 만들어 그 자리에 넣음.
- 표 칸 경계 끌기(`wireColResize`): 첫 줄 칸에 `width="NN.N%"` 저장(sanitize 허용). 경계 더블클릭하면 너비 초기화.
- 번호·글머리 목록 줄에서 `[] ` → 그 줄만 할 일 목록으로 빠짐(`liToTask`), 뒤 번호는 `ol[start]`로 이어짐(sanitize 허용).
- 목록 줄에서 `[] ` → 줄은 그대로, 그 자리에 작은 체크 상자 `span.ick`(`.on`=체크). 편집·보기 화면 모두 누르면 체크(보기는 바로 저장). 일반 글줄의 `[] `는 예전처럼 줄 전체가 할 일.
- `/`·`@` 메뉴: 글자를 지우다가 커서 앞이 `/글자`·`@글자`면 메뉴가 다시 열림(richInput의 delete 처리).
- 옵션 패널 새로 만들 때 예시 기본값(MoveClockWise 등) 없음: 빈 제목 + 빈 줄 1개.
- 프로퍼티 설명을 드래그로 고른 채 "+ 더 넣기 → 옵션 패널" → `optsFromRange`가 자동으로 채움: 목록 없는 첫 줄=패널 제목, 이름 줄+목록=한 줄. 데이터 타입(Int/Float→숫자, bool→체크, ENUM→드롭다운), 기본 값→값, 나머지(단위·동작·하위 목록)→설명. 형식 안 맞거나 안 골랐으면 빈 패널. 원래 글은 그대로 두고 그 아래에 넣음.
- 옵션 패널·플로우·간트 블록: 한 번 누르면 고르기(`xsel`, 파란 테두리) → Delete/Backspace로 지우기, Enter·두 번 누르기·✎ 단추로 편집. 🗑 지우기 단추. 드래그 범위에 블록이 있으면 같이 지움. 빈 줄에서 Backspace/Delete하면 옆 블록이 먼저 골라짐 (`selXBlock`, `delXBlock`, `xBlockKeys`).
- `optsFromRange`는 줄을 펴서 읽음: 목록 속 문단·div로 들어간 이름 줄도 찾음.
- // 날짜·상태 고르기 창이 열린 채 글 칸에서 Enter → 줄 안 바꾸고 확인만 (Ctrl+Enter 등은 그대로).
- 페이지 아래 "이 페이지를 링크한 곳" 목록 숨김: `SHOW_BACKLINKS = false` (다시 보이려면 true).
- ★ 즐겨찾기(각자): 페이지 머리 ☆ 단추·⋯ 메뉴로 넣기/빼기, 오른쪽 위에 표시. `wiki_favs/{uid}` {ids} + 이 브라우저 캐시. 규칙에 wiki_favs 추가 필요. (예전 팀 공용 quickLinks 설정은 안 씀)
- 📎 참조 시스템 상자(`refBoxHTML`, `wireRefBox`, `openRefPicker`, `saveRefs`): 페이지마다 오른쪽 위, 페이지 데이터 `refs: [id]`. 화면 여유 있으면 본문 오른쪽 바깥(`side`), 좁으면 제목 옆 오른쪽(`top`). 비면 흐린 점선 상자.
- 💬 본문 글 골라서 댓글: 보기 화면에서 글을 드래그 → 💬 댓글 단추 → 댓글 상자 위에 인용 → 등록 시 댓글에 `quote` 저장. 본문엔 `mark.cqm` 밑줄(보기에서만, 저장할 땐 `unsortClone`이 뺌). 밑줄 누르면 댓글로, 댓글의 인용 누르면 본문으로.
- 형광펜: 글자 아래 절반만 칠함(`mark`, linear-gradient). 색 클래스 `hl-g/p/b/o/v`(없으면 노랑), sanitize 유지. 툴바 `가`(마지막 색으로 칠하기/같은 색이면 지우기) + `▾`(색 고르기·지우기). Ctrl+Alt+Y도 마지막 색. 마지막 색은 `wiki-hl`에 기억.
- 구글 문서식 옆 댓글: 본문 오른쪽 여백이 280px 이상이면 💬 댓글 → 고른 글 높이에 쓰기 칸(`#cDraft`, `sideQuote`), 등록하면 오른쪽 카드(`#cRail .rcard`, `buildRail`, `layoutRail` — 겹치면 아래로, 참조 시스템 상자 아래부터). 카드·밑줄 서로 강조, 카드 누르면 아래 댓글 전체로. 여백 좁으면 예전처럼 아래 댓글 칸.
- 참조 상자 클래스는 `rb-side/rb-top/rb-empty` (`.side`·`.empty`는 다른 곳과 겹쳐서 바꿈).
- 플로우차트 편집기: 상자 두 번 누르기·F2·고른 상자에서 바로 글자 치기 → 상자 위에서 제목 고치기(`.fe-inl`). 블록 위 단추 줄 `.xbar`(⠿ 옮기기·✎ 편집·🗑 지우기, 마우스 올리면).
- 배치: 같은 단계 안에서 부모↔자식 가운데 맞추기(순서 유지 최소 이동, PAV) — 트리가 가운데 정렬됨. 세로 상자 너비 160px.
- 플로우 보기(XMind·draw.io 참고): 가지 접기 `.fc-fold`(−/+N, 편집기에서 접으면 `fold:true`로 저장 = 기본 상태, 보기에서 접기는 그 자리에서만), ⊟ 모두 접기/⊞ 모두 펼치기, 🔍 이 가지만(고른 상자와 그 아래만, 위에 경로 `fc-crumb`), 우클릭 메뉴. 링크한 페이지에 플로우차트가 있으면 ⊕ 이어 보기 → 그 플로우를 아래에 점선으로 붙여 보기(`pageFlow`, id는 `부모~원래id`, 5단계·순환 막음). 단계 이름 있으면 띠 `.fc-band`.
- 어두운 테마 드롭다운: `color-scheme` + `select option` 색.
- 상자의 ↗ 누르면 링크 열기(보기).
- 플로우 편집기 링크 칸: 검색되는 고르기 칸(`wirePagePick`, `.pk`) — 페이지 경로로 검색(초성 포함), ↑↓ Enter, https://로 시작하면 웹 주소, ✕로 빼기.
- 점을 잡았다 같은 상자에 놓으면 아무 일 안 함(자기 자신 연결 안 생김).
- 같은 단계 정렬: 1순위 부모 자리(형제끼리 부모 밑에 모임), 2순위 ↑↓로 정한 순서(`ord`, 이제 형제 안에서만 의미).
- 플로우 편집기 줌: 머리줄 − / 100%(누르면 화면 맞추기) / +, Ctrl+휠(마우스 자리 기준), Ctrl+0·Ctrl+=·Ctrl+-, 빈 곳 끌어서 둘러보기(`flowPan`). 처음 열 때 넓으면 자동 맞춤. 고칠 때마다 다시 그려도 줌·스크롤 위치 유지(`render` → `renderCore`).
- 플로우 배치는 '처음 연결한 부모'(`L.prim`) 하나만 따름 → 상자는 그 부모 밑에 붙음. 다른 부모에서 오는 선은 그림만(같은 줄이면 줄 위로 둥근 점선 `.fc-e.side`).
- 편집기: 상자를 끌어서 같은 부모의 형제 사이에 놓으면 순서 바뀜(`onReorder` → 형제들 `ord` 다시 매김). 놓을 자리 파란 막대 `.rb/.ra`.
- 편집기 그림 칸(`.fc-scroll`)이 창을 꽉 채움(`.fe-canvas .fc` absolute inset 0).
- 플로우 편집기 여러 개 고르기: 빈 곳 끌기 = 네모 범위 선택(`.fc-marq`, `onMarquee`), Shift/Ctrl+클릭 = 더하기·빼기, `sel = {nodes:[]}` → 패널에서 모양·색 한꺼번에, 복제, 삭제(Del). 화면 이동은 스페이스 누른 채 끌기 또는 가운데 단추 끌기(`panKey`).
- 긴 제목: 상자 안에서 줄바꿈(`overflow-wrap:anywhere`), 길면 글자 자동 축소(`fc-long` 12px / `fc-long2` 11px).
- 플로우 보기 설명 팝업: 상자 누르면 뜸 → 차트 바깥 누르기·빈 곳 누르기·Esc·같은 상자 다시 누르기로 닫힘. 📍로 고정한 것만 남음(📌 누르면 풀림). (`el.__clearSel` + 문서 전체 pointerdown/Esc 한 번 등록)
- 플로우 상자 색: 테두리 전체 + 옅은 바탕(밝은 16%/어두운 24%) + 굵은 왼쪽 띠(`--nc`). 모양 그림(.fc-shape) 상자는 그림 안을 칠함.
- 페이지 편집 중(#ed 안) 플로우: 상자 누르기·두 번 누르기·↗로 링크 안 열리고 설명 팝업도 안 뜸(`inPageEd`). 두 번 누르면 플로우차트 편집 창.
- 플로우 상자 색: 테두리 전체 + 옅은 바탕(밝은 16%/어두운 24%) + 굵은 왼쪽 띠(`--nc`). 모양 그림(.fc-shape) 상자는 그림 안을 칠함.
- 페이지 편집 중(#ed 안) 플로우: 상자 누르기·두 번 누르기·↗로 링크 안 열리고 설명 팝업도 안 뜸(`inPageEd`).
- ⏱ 타임라인 블록 `div.tline[data-tline]` (`/timeline`·더 넣기): {title, items:[{g 묶음, t 트랙, n 이름, s 시작초, e 끝초(없으면 노티파이◆), c, note}]}. 트랙 = (묶음, 트랙) 처음 나온 순서, 위가 우선순위(겹치면 위가 '이기는 것'). 보기: 눈금(초), 스테이트 막대·노티파이 ◆, 빨간 재생 헤드(눌러서·끌어서 이동), ▶ 재생(실시간), ☰ 흐름(시간순 시작/끝/노티파이 목록, 누르면 그 시점), 아래 줄에 지금 이기는 것·같이 켜진 것·노티파이. 편집기: 표(묶음·트랙·이름·시작·끝·색·설명) + 미리보기, 엑셀 붙여 넣기. 함수 `cleanTline`, `mountTline`, `openTlineEditor`, `prepTlineBlock`.
- 타임라인 빗금: 막대마다 앞 빗금 `bi`·뒤 빗금 `bo`(초) → 막대 앞·끝에 사선 무늬(`.tl-hb`). 헤드가 빗금 안이면 "빗금 구간" 표시, 흐름 목록에 ▨ 앞 빗금 끝 / 뒤 빗금 시작. 같은 줄에 여러 막대 = 트랙 이름 같게.
- 색 15가지: `FLOW_COLORS`에 분홍 pink·하늘 sky·청록 teal·연두 lime·갈색 brown·남색 navy·자주 magenta·검정 black 추가 (플로우 상자·선·화살표, 간트, 타임라인, 색 견본 공통). 새 색 넣을 땐 "/* 추가 색 */" CSS 줄도 같이.
- 언리얼 데이터 → 표: 편집기에 글로 붙여 넣으면 `dataGrid`가 알아봄 — 데이터 테이블 CSV(첫 칸 ---), JSON 내보내기(배열/객체), 엑셀 탭, 복사한 구조체 글 `(Key=Value,...)`(한 줄=이름/값 표, 여러 줄=열 표). 10.000000 → 10. .csv/.json/.tsv/.txt 파일을 끌어 놓아도 표(2MB까지). 보통 문장은 그대로(두 줄 이상·열 수 같아야 표).

## Firebase 프로젝트 옮기기 (monster-ref → 위키 전용)
- 팀원 관리 화면 맨 아래 **백업 · 옮기기**: `backupWiki` (wiki_pages·wiki_history·wiki_comments·wiki_members + wiki_meta/settings·people → JSON, Timestamp는 `{__ts}`), `restoreWiki` (400개씩 batch set, 같은 id 덮어씀). 알림(wiki_notes)·즐겨찾기(wiki_favs, uid 기준)·가입 요청은 안 옮김. 이 브라우저 모드는 localStorage 통째.
- 새 프로젝트 규칙: `firestore.rules.wiki-own.txt` (전체 파일, 위키만). 댓글 create에 관리자 예외(남의 댓글도 가져오기 가능) — 기존 `firestore.rules.wiki.txt`에도 같은 줄 반영.
- 순서: 옛 위키에서 백업 내려받기 → 새 프로젝트(Firestore·Auth 구글/이메일·웹앱·승인된 도메인 ththys.github.io) → 규칙 게시 → `config.js` firebase 값 교체 → 관리자로 로그인 → 백업 가져오기. 이메일 가입 팀원은 새로 가입(팀원 목록은 옮겨져서 승인은 안 해도 됨).
- 파일 없이 옮기기: config.js에 `firebaseFrom`(예전 프로젝트 값)을 넣으면 팀원 관리에 "↪ 예전 프로젝트에서 바로 가져오기" — 두 번째 Firebase 앱("old")으로 구글/이메일 로그인 → `bkCollect`로 읽고 `bkWrite`로 지금 프로젝트에 씀.
- 2026-11-30: config.js를 위키 전용 프로젝트 `design-wiki-a7fb4`로 바꿈, `firebaseFrom`=monster-ref (옮긴 뒤 지워도 됨).
- 보안 점검(2026-11-30): `wiki_meta/settings`는 로그인 전에도 읽히는 문서라 이메일을 안 남김(가입 막기 저장·옮기기 모두 `{signupClosed, at}`만). 사진(JPEG·PNG)은 올리기 전 캔버스로 다시 그려 EXIF(촬영 위치·기기) 제거 + 긴 변 2560px(`cleanImage`). GIF·WEBP·영상은 그대로(EXIF 남을 수 있음).
- 저장할 때 `trimTail`: 페이지 맨 끝 빈 줄들, 표 칸·목록·패널 끝의 빈 줄바꿈 제거. 편집 열 때 끝이 블록(표·차트 등)이면 쓸 자리용 빈 줄을 붙이고(저장 땐 빠짐), 바뀜 비교도 trimTail 기준.
- 댓글(쓰기·고치기)도 `richBox.html()`에서 trimTail.
- 표 전체 너비: `table[data-w=15~99]`(+style width %, sanitize 유지), 왼쪽에 붙음. 표 오른쪽 끝을 끌거나(`tblEdgeAt`) 표 막대 "↔ 너비"(꽉/3/4/2/3/절반/1/3/1/4). 오른쪽 끝 두 번 누르면 꽉 채우기로.
- 표 칸 ↑↓(`tableArrow`): 칸의 첫/마지막 줄이면 같은 열 위/아래 칸으로, 표 끝이면 표 앞/뒤 줄로(없으면 빈 줄 만듦). 편집 열 때 빈 칸엔 `<br>`(커서 자리, 저장 땐 trimTail로 빠짐).
- 칸 너비 정한 표에서 열 추가·삭제 시 `fixColWidths`: 새 열에 1/n 몫, 나머지는 비율대로 줄여 합 100% (예전엔 새 열이 0px라 안 보였음).
- 표 여러 칸 고르기(`wireCellSelect`, 상태 `tsel`={tbl,r0,c0,r1,c1}): 칸에서 끌어 다른 칸으로 / Shift+클릭 / 고른 뒤 Shift+화살표로 넓히기. Delete=비우기, Ctrl+C·X=탭 글+표로 복사(잘라내기는 비움), 표 막대에 "N칸 · 칸 합치기 · 비우기", Esc 풀기. 칸에 엑셀(탭 글·표 HTML) 붙여 넣으면 그 칸부터 채우고 모자라면 줄·칸 늘림(`pasteGridInto`). 칸 안 `[] ` → 체크 상자 `span.ick`.
- (버그 수정 12-03) trimTail이 맨 끝의 차트 블록(div.flow/gantt/tline/opts/toc/include — 속이 빈 div)을 빈 줄로 보고 지우던 문제: 이제 속성 없는 맨 div만 빈 줄로 봄. 11-30~12-03 사이 저장으로 사라진 차트는 히스토리에서 되살리기.
- 플로우 배치: 맨 윗줄은 만든 순서(`ord` 있으면 그 순서) 고정 — 아래 줄 모양(접기 등)에 따라 안 움직임, 새 상자는 맨 오른쪽. 아래 줄은 부모 자리 따라감. (위로 거슬러 정렬하던 단계 없앰)
- 이모지: ✅❌✔️✖️⭕☑️ 맨 앞 + 한글 검색어(체크·브이·엑스·동그라미). `/·@·:` 고르기 목록은 키보드로 내리면 같이 스크롤.
- 수정 기록 창 넓게(xl), 미리보기 표는 너비 무시하고 글자 안 부서지게. 너비 정한 표(data-w)는 table-layout:auto, 칸 글자 keep-all.
- 표 막대 "⤡ 행↔열": 행과 열 맞바꿈(머리 행이 있으면 새 첫 행이 머리), 합친 칸 있으면 막음.
- 글자 크기 `#fsSel`: 고른 줄(P·제목·LI) 또는 커서가 있는 표 전체(여러 칸 골랐으면 그 표)에 `fs-1`(12px)·`fs-2`(13.5px)·보통·`fs-4`(17)·`fs-5`(20). sanitize 유지. 표는 작게면 칸 여백도 줄임. 데이터 표(열 8개 이상) 붙여 넣으면 기본 fs-2.
- 붙여 넣기 `oneLine`: 복사한 게 목록 한 칸(겹친 목록 한 줄 포함)이나 문단 하나뿐이면 글머리·문단 껍데기 빼고 글(굵게 등 서식은 유지)만 넣음. 여러 줄이면 그대로.
- 목록 정리 `fixLists`(sanitize 끝에서): 자기 글 없이 안쪽 목록만 든 li(글머리 두 개 겹침)는 앞 li 밑으로 붙이고, 앞 li 없으면 안쪽 항목을 한 단계 위로.
- 플로우: 맨 위 상자가 다른 가지(나무)끼리는 같은 줄에서 간격 3.5배(`rootOf`, `gapAt`). 두 번째 부모에서 오는 선(처음 부모가 아닌 선)은 흐린 점선.
