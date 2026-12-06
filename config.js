// 디자인 위키 설정
// 공개 저장소라 이메일 같은 개인정보는 여기 적지 마세요. 팀원 권한은 Firebase 규칙에서 정합니다.
window.WIKI_CONFIG = {
  // 위키 이름 (상단·사이드바에 보임)
  spaceName: "왕사슴가이즈 컴퍼니",

  // 데이터 저장 (Firebase) — 위키 전용 프로젝트
  // 비워 두면 "이 브라우저에만 저장" 모드로 동작합니다.
  firebase: {
    apiKey: "AIzaSyDeT3j1ay72SLo75LLJ0zzCJiFx4dLH3cU",
    authDomain: "design-wiki-a7fb4.firebaseapp.com",
    projectId: "design-wiki-a7fb4",
    storageBucket: "design-wiki-a7fb4.firebasestorage.app",
    messagingSenderId: "968561730259",
    appId: "1:968561730259:web:73f689faf509699fafaa26"
  },

  // 이미지·영상 올리기 (Cloudinary). 새 파일은 목록의 마지막 계정으로 올라갑니다.
  cloudinary: [
    { cloudName: "evqhgyll", uploadPreset: "monster_ref" }
  ],

  // 가입 요청이 오면 관리자에게 확인 메일 보내기 (EmailJS 무료, 받는 메일 주소는 EmailJS 템플릿에만 적음)
  // 비워 두면 메일 없이 위키의 "팀원 관리"에만 요청이 쌓여요. 하루 3개까지.
  notify: {
    emailjs: { serviceId: "", templateId: "", publicKey: "" }
  }
};
