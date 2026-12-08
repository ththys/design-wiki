# 디자인 위키 — 프로젝트 규칙 (Claude Code용)

게임 **전투 기획자(사용자, 관리자)** 와 팀원이 같이 쓰는 **컨플루언스 비슷한 위키**. 빌드 없는 HTML 한 파일 + Firebase(Firestore·Auth) + Cloudinary.

- 사이트: https://ththys.github.io/design-wiki/ (GitHub Pages, `main` 브랜치 루트, `.nojekyll`)
- 저장소: https://github.com/ththys/design-wiki — **공개 저장소**. 이메일·실명·비밀번호를 커밋하지 말 것
- Firebase: 위키 전용 프로젝트 `design-wiki-a7fb4` (2026-11-30에 `monster-ref`에서 옮김, 12-05 옮기기 완료 확인 후 `firebaseFrom` 설정과 "바로 가져오기" 기능(`migrateFromOld`) 모두 지움. 옮길 일이 있으면 백업 파일 내려받기·가져오기를 씀)
- Cloudinary: cloud `evqhgyll`, preset `monster_ref`(Unsigned, 사용자의 다른 앱 "레퍼런스 아카이브"와 같이 씀), 위키 업로드는 `wiki` 폴더

## 사용자와 소통하는 방식

- 한국어, 짧은 반말 요청("해줘", "이거 왜 이래", 스크린샷만)이 많음. 답은 **쉬운 한국어, 기술 용어 없이**. 바뀐 점은 목록으로 짧게.
- 배포 후에는 항상 **Ctrl+Shift+R(강력 새로고침)** 안내.
- 콘솔 작업처럼 사용자가 직접 해야 하는 일은 **붙여 넣을 내용을 통째로** 준다(규칙은 `rules_version`부터 끝까지 전체). 일부만 끼워 넣으라고 하면 실패함.
- 크고 애매한 작업은 먼저 묻는다. "어케 동작할지 이야기하고 해줘"라고 하면 계획을 먼저 말하고 만든다.
- 사용자가 작업 중에 새 요청을 계속 보냄 → 하던 것 마무리하고 같이 반영.

## 실행·테스트·배포

| 할 일 | 명령 |
|---|---|
| 로컬로 보기 | `python3 -m http.server` → `http://localhost:8000/index.html?local` (`?local` = 클라우드 없이 이 브라우저 저장) |
| 문법 확인 | `node -e "const s=require('fs').readFileSync('index.html','utf8');[...s.matchAll(/<script>([\s\S]*?)<\/script>/g)].forEach(x=>new Function(x[1]));console.log('ok')"` |
| 스모크 테스트 | `python3 tests/smoke_test.py` (Playwright + Chromium, 로컬 모드, 약 90개 항목, 5~8분, 마지막 줄 `OK`) |
| 배포 | `git push` → Pages 자동. 확인: `gh api "repos/ththys/design-wiki/actions/runs?per_page=1" --jq '.workflow_runs[0]\|.head_sha[0:7]+" "+.status+" "+(.conclusion//"")'` |

- 커밋 메시지: 한국어 한 줄로 무엇이 바뀌었는지. 환경 변수 없음. 설정은 `config.js`(`window.WIKI_CONFIG`).
- 새 기능은 `tests/smoke_test.py` 끝(`check("자바스크립트 오류 없음"` 바로 앞)에 확인 항목을 추가.
- 테스트에서 한글 입력은 `type_ko(pg, "...")`(IME 흉내). 테스트 파일 안 변수 `b`는 브라우저라 덮어쓰지 말 것.

## 파일 구조

| 파일 | 내용 |
|---|---|
| `index.html` | 앱 전체 (약 4,000줄, CSS+JS 한 파일). 외부: Google Fonts, Firebase compat SDK 10.12.2 |
| `config.js` | `spaceName`, `firebase`(웹 설정, 공개돼도 되는 값), `cloudinary[]`(새 업로드는 마지막 계정), `notify.emailjs`(비어 있음, 안 씀) |
| `firestore.rules.wiki-own.txt` | **지금 쓰는** 위키 전용 프로젝트 규칙 전체(관리자 이메일은 `me@example.com` 자리표시자) |
| `firestore.rules.wiki.txt` | 예전(monster-ref 공유) 시절 위키 부분 규칙 |
| `tests/smoke_test.py` | Playwright 스모크 테스트 |

## 동작 구조

- **저장 모드**: `config.js`에 Firebase가 있고 주소에 `?local`이 없으면 클라우드, 아니면 localStorage `wiki-v1`. 코드의 `store` 객체가 두 모드를 감쌈. 클라우드에선 페이지 전체를 `onSnapshot`으로 받음.
- **로그인·권한**: 관리자 = 규칙 `isWikiAdmin()` 이메일(콘솔에만). 팀원 = 가입 요청 → 관리자가 `#/members`에서 승인 → `wiki_members/{소문자 이메일}`. 가입 요청 하루 3개, 가입 막기 토글(`wiki_meta/settings.signupClosed`). 이메일 인증·관리자 알림 메일 없음.
- **Firestore 컬렉션**: `wiki_pages`(title, html, text, parent, order, links[], refs[], createdBy/updatedBy{email,name}, version, trashedAt…), `wiki_history`, `wiki_comments`(html, text, parent, quote, re{}), `wiki_notes`(알림), `wiki_members`, `wiki_requests`, `wiki_favs/{uid}`(즐겨찾기), `wiki_meta/people`·`settings`·`signup`. 히스토리·댓글은 `where("pageId")`만 → 색인 필요 없음(`orderBy` 넣지 말 것).
- **홈 꾸미기**: `wiki_pages/_home`(banner, bannerPos, intro)에 저장. `setPages()`에서 빼서 `homeDoc`에 두므로 트리·검색·목록·휴지통엔 안 나옴. 팀원 누구나 수정, 수정 기록 없음.
- **🔒 나만 보기**: 페이지·수정 기록·댓글에 `priv`(true/false). 관리자만 페이지 위 "🔒 나만 보기" 단추로 하위까지 한꺼번에 바꿈(`togglePriv`·`store.setPriv`). 팀원은 `where("priv","==",false)`로만 받고 규칙도 그렇게 막음(`privQ`). 새 문서는 `priv`를 꼭 넣을 것(`savePage`·`addHistory`·`addComment`가 자동으로 채움). 빠진 문서는 관리자 화면이 `privFill()`로 채움.
- **`wiki_meta/settings`는 로그인 전에도 누구나 읽음** → 이메일 등 개인 정보를 넣지 말 것.
- **본문 HTML**: 저장·보기·붙여 넣기 모두 `sanitize()`(허용 태그·클래스 목록 방식) → 끝에서 `fixLists()`. 저장할 때 `trimTail()`(맨 끝 빈 줄 제거).
- **블록**(본문에 JSON 속성, 보기 때 그림): 플로우 `div.flow[data-flow]`(`cleanFlow`·`layoutFlow`·`mountFlow`·`openFlowEditor`), 간트 `div.gantt`, 타임라인 `div.tline`(초 단위 스테이트·노티파이), 옵션 패널 `div.opts`. 편집기에선 `prepEditor()`가 `contenteditable=false` 상자로 만들고 위에 `.xbar`(옮기기·편집·지우기).
- **되돌리기**: 편집기 자체 기록 `ed.__u` / `snapNow()` / `doUndo()`. 브라우저 기본 되돌리기 안 씀.
- **이미지**: Cloudinary Unsigned 업로드. JPEG·PNG는 올리기 전 `cleanImage()`로 다시 그려 위치정보 제거 + 긴 변 2560px.
- **브라우저 저장 키**: `wiki-v1`, `wiki-open`, `wiki-theme`, `wiki-width`, `wiki-sidew`, `wiki-side`, `wiki-draft:<id>`, `wiki-hl`(형광펜 색), `wiki-favs[:uid]`.

## 화면 (주소 해시)

| 주소 | 화면 | 사용자가 부르는 이름 |
|---|---|---|
| `#/` | 개요 | 홈, 개요 |
| `#/p/<id>` (`/c/<댓글id>`) | 페이지 보기(참조 시스템 상자·옆 댓글 카드·댓글) | 페이지 |
| `#/p/<id>/edit` | 편집 | 편집, 글쓰기 |
| `#/new` `#/new/<부모id>` | 새 페이지 | 만들기 |
| `#/recent` `#/search/<q>` `#/trash` | 최근 수정·검색·휴지통(7일 뒤 영구 삭제) | |
| `#/members` | 팀원 관리(관리자만) + 맨 아래 **백업 · 옮기기** | 팀원 관리 |

사용자 말 ↔ 코드: "바로가기/즐겨찾기" = `quickLinks`(이름만 남음, 지금은 각자 즐겨찾기) · "참조 시스템" = `refBox` · "옵션 패널" = `div.opts` · "흐름도/플로우" = `div.flow` · "타임라인" = `div.tline` · "옆 댓글" = `#cRail` · "형광펜" = `mark.hl-*` · "행간"/"글자 크기" = `lh-*`/`fs-*`

## 사용자가 정한 규칙 (뒤집지 말 것)

1. 주소는 `ththys.github.io/design-wiki/` 따로 (아카이브 안 하위 폴더는 거절).
2. 화면은 아틀라시안 컨플루언스 비슷하게. 단축키·입력 문자도 컨플루언스와 겹치면 컨플루언스 기준, 우리만 있는 건 따로 분류. 아틀라시안 로고·이름은 안 씀.
3. 팀원은 스스로 가입 요청, 관리자가 위키 안에서 승인. 관리자 알림 메일·이메일 인증 단계는 없앰(메일이 안 와서 막혔고, 승인이면 충분).
4. 가입 요청 하루 3개까지, 관리자가 가입 자체를 막는 버튼.
5. 공개 저장소 → 관리자 이메일은 저장소에 넣지 않는다(콘솔 규칙에만, 견본엔 `me@example.com`).
6. 무료로 운영 (Firebase Spark, Cloudinary Free, GitHub Pages).
7. **`confirm()`·`prompt()`·`alert()` 절대 금지** — 사용자 브라우저에서 막혀 있음. `askModal()`, `askText()`, `modal()` 사용.
8. "용어 설명집" 옆 패널은 거절함 → 대신 페이지마다 **참조 시스템** 상자, 오른쪽 맨 위는 **각자 즐겨찾기**.
9. 목록 글머리를 지우면 그 자리에서 글을 쓴다(줄이 위로 붙지 않음, `in-1`로 위치 유지).
10. 옵션 패널을 새로 만들 때 예시 값을 넣지 않는다(빈 제목 + 빈 줄).
11. 플로우차트: 상자는 **처음 연결한 부모 밑**에 붙고, **맨 윗줄은 만든 순서**(새 상자는 맨 오른쪽, 책 읽듯), 다른 나무끼리는 간격을 띄운다. 두 번째 부모 선은 점선.
12. 페이지 편집 중엔 플로우 상자를 눌러도 링크로 안 간다(보기 화면에서만 링크).
13. 타임라인은 "몽타주"라는 말을 이름에서 뺀다. 단위는 초.
14. "이 페이지를 링크한 곳" 목록은 숨김(`SHOW_BACKLINKS=false`, 다시 원하면 켬).
15. 맨 끝 Enter 빈 줄은 저장하지 않는다(페이지·댓글).

## 작업 방법

1. `git pull` → `index.html` 수정 (DOM을 직접 바꾸는 기능은 그 앞에 `snapNow()`)
2. 문법 확인 → `python3 tests/smoke_test.py` (`OK`까지)
3. 커밋(한국어 한 줄) + 끝에 사용 중인 도구의 공동 작성자 줄 → `git push` → 배포 확인 명령
4. 사용자에게 쉬운 말로 바뀐 점 + **Ctrl+Shift+R**
5. Firebase 규칙·Cloudinary 설정이 바뀌면 붙여 넣을 내용을 통째로 준다(규칙은 `firestore.rules.wiki-own.txt` 전체, 이메일은 대화에서 받은 값으로 채워 **채팅에만**)

## 주의할 점

- 새 CSS 클래스 이름은 먼저 검색: `.side`, `.empty`, `.on`, `.drop` 등이 이미 다른 곳에 있어 겹친 적 있음.
- `sanitize()`는 허용 목록 방식 → 새 클래스·속성을 본문에 저장하려면 sanitize에도 추가.
- 블록(div.flow 등)은 저장된 HTML에서 **속이 빈 div**다. "빈 줄 지우기" 같은 처리에서 빈 div로 오인하지 말 것(실제로 차트가 지워진 적 있음).
- 같은 요소에 전역 리스너(`addEventListener`를 window/document에)를 다시 그릴 때마다 붙이지 말 것 → 한 번만 등록하고 상태 변수로.
- 메뉴(`showMenu`)를 여는 단추는 문서 클릭이 바로 닫으므로 `e.stopPropagation()` 또는 닫기 예외 목록에 넣기.
- 표 칸 너비(`width%`)가 있는 표에 열을 넣으면 새 열이 0px → `fixColWidths()`.
- Firestore 규칙에 삼항식(`? :`) 쓰지 말고 `||`, `&&`만.

이어받을 땐 `HANDOFF.md`를 먼저 읽는다.
