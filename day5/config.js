// Supabase 연결 설정 (브라우저용, 공개해도 되는 값만)
//
// 비워 두면 이 브라우저의 localStorage에 저장합니다.
// 채우면 Supabase의 deadlines 표에 저장합니다 (다른 기기에서도 같은 데이터).
//
// SUPABASE_KEY에는 공개용 키(sb_publishable_... 또는 anon)만 넣습니다.
// 비밀 키(sb_secret_..., service_role)는 절대 넣지 않습니다.
// 공개용 키를 쓰려면 supabase.sql의 RLS 규칙을 먼저 실행해야 합니다.
window.DEADLINE_CONFIG = {
  SUPABASE_URL: "https://hpsabfzfalswuehlnsoi.supabase.co",
  SUPABASE_KEY: "sb_publishable_8RsBM2Q6tmf9l385NGR6tQ_LLJdiZjO",
};
