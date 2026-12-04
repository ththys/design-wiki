# 디자인 위키

팀이 같이 쓰는 기획 문서 위키입니다. 페이지 트리, 컨플루언스식 편집기(표·패널·할 일·이미지·플로우차트·간트·타임라인·옵션 패널), 검색, 수정 기록·되돌리기, 댓글(옆 댓글·멘션·알림), 즐겨찾기, 참조 시스템 상자가 있습니다.

- 주소: https://ththys.github.io/design-wiki/
- 파일: `index.html`(앱 전체), `config.js`(Firebase·Cloudinary 설정), `firestore.rules.wiki-own.txt`(권한 규칙 견본)
- 데이터: 위키 전용 Firebase 프로젝트의 `wiki_*` 컬렉션 · 이미지: Cloudinary (`wiki` 폴더)
- 테스트: `python3 tests/smoke_test.py` (주소 뒤 `?local` = 이 브라우저 저장 모드)

## 팀원 추가
팀원이 위키 로그인 화면에서 **가입 요청** → 관리자가 위키의 **팀원 관리**에서 승인.

이어받는 사람(또는 LLM)은 [CLAUDE.md](CLAUDE.md)와 [HANDOFF.md](HANDOFF.md)를 먼저 읽으세요.
