-- 가상 회사 규정 데이터 + 벡터 저장 준비
-- Supabase 대시보드 > SQL Editor 에 통째로 붙여넣고 Run 하세요.
-- (실습용으로 지어낸 '가상회사'의 규정입니다. 실제 회사와 관계없습니다.)

-- 1) 벡터 기능(pgvector) 켜기
create extension if not exists vector with schema extensions;

-- 2) data 표: 규정 한 조항 = 한 행
create table if not exists public.data (
  id         bigint generated always as identity primary key,
  category   text not null,
  title      text not null,
  content    text not null,
  embedding  extensions.vector(768),   -- Gemini 임베딩 (768차원)
  created_at timestamptz not null default now()
);

-- 3) RLS 켜기: 공개용 키 규칙(policy)을 만들지 않으므로 브라우저에서는 읽기도 막힘.
--    벡터 저장은 내 컴퓨터의 embed.py 가 비밀 키로만 합니다.
alter table public.data enable row level security;
revoke all on public.data from anon, authenticated;
-- embed.py(비밀 키)가 읽고 벡터를 저장할 수 있게. 최근 Supabase는 새 표 권한을 자동으로 주지 않음
grant select, update (embedding) on public.data to service_role;

-- 4) 가상 규정 데이터 (이미 들어 있으면 넣지 않음)
insert into public.data (category, title, content)
select * from (values
  ('근무', '근무 시간', '기본 근무 시간은 오전 9시부터 오후 6시까지이며, 점심시간은 낮 12시부터 오후 1시까지 1시간이다. 주 40시간을 기준으로 한다.'),
  ('근무', '유연 근무제', '직원은 오전 8시에서 10시 사이에 출근 시간을 선택할 수 있다. 하루 8시간 근무를 지키면 퇴근 시간도 그에 맞춰 조정된다. 선택한 시간은 매월 1일까지 팀장에게 알린다.'),
  ('근무', '재택 근무', '입사 3개월이 지난 직원은 주 2회까지 재택 근무를 신청할 수 있다. 신청은 전날 오후 3시까지 근태 시스템에 등록하고, 근무 중에는 메신저에 접속해 있어야 한다.'),
  ('근무', '초과 근무', '초과 근무는 사전에 팀장의 승인을 받아야 하며, 주 12시간을 넘을 수 없다. 오후 10시 이후 근무는 야간 수당 대상이다.'),
  ('휴가', '연차 휴가', '1년 동안 80% 이상 출근한 직원에게 15일의 연차를 준다. 입사 1년 미만 직원은 한 달 개근할 때마다 1일씩 생긴다. 연차는 반차(4시간) 단위로도 쓸 수 있다.'),
  ('휴가', '휴가 신청 절차', '휴가는 사용일 3일 전까지 근태 시스템으로 신청하고 팀장의 승인을 받는다. 갑작스러운 질병 등 부득이한 경우에는 당일 오전 9시 30분까지 팀장에게 연락한 뒤 사후에 신청한다.'),
  ('휴가', '경조사 휴가', '본인 결혼 시 5일, 자녀 결혼 시 1일, 배우자 출산 시 10일, 부모 및 배우자 부모 사망 시 5일의 유급 휴가를 준다. 증빙 서류는 휴가 후 7일 안에 제출한다.'),
  ('휴가', '병가', '질병이나 부상으로 일할 수 없는 경우 연간 30일까지 병가를 쓸 수 있다. 3일 이상 연속으로 쓰면 의사의 진단서를 제출해야 한다.'),
  ('비용', '출장비', '국내 출장 시 숙박비는 1박에 10만 원, 식비는 하루 3만 원까지 실비로 지원한다. 교통비는 대중교통을 원칙으로 하며, 출장 후 5일 안에 영수증과 함께 정산을 신청한다.'),
  ('비용', '법인카드 사용', '법인카드는 업무 목적에만 쓸 수 있으며, 1회 50만 원을 넘는 결제는 사전에 부서장의 승인을 받는다. 주류 판매점, 유흥업소에서는 사용할 수 없다.'),
  ('비용', '교육비 지원', '직무와 관련된 교육, 자격증 응시료, 도서 구입비를 연간 100만 원까지 지원한다. 교육을 마친 뒤 수료증이나 영수증을 제출하면 다음 달 급여와 함께 지급한다.'),
  ('보안', '비밀번호 관리', '업무용 계정의 비밀번호는 12자 이상으로 영문, 숫자, 특수문자를 섞어 만들고 90일마다 바꾼다. 비밀번호를 다른 사람과 공유하거나 메모로 남겨 두면 안 된다.'),
  ('보안', '외부 저장장치', '회사 자료를 USB 등 외부 저장장치에 복사하려면 보안팀의 사전 승인이 필요하다. 승인 없이 개인 클라우드나 개인 메일로 회사 자료를 보내는 것은 금지한다.'),
  ('보안', '방문객 출입', '외부 방문객은 1층 안내데스크에서 신분증을 확인한 뒤 방문증을 받아야 하며, 사무 공간에서는 담당 직원이 항상 함께 있어야 한다.'),
  ('복지', '건강검진', '모든 직원은 매년 1회 회사 지정 병원에서 종합 건강검진을 무료로 받을 수 있다. 검진 당일은 유급 휴가로 처리한다.'),
  ('복지', '식대 지원', '점심 식대로 하루 1만 원을 지원하며, 사내 식당 이용 시 자동으로 차감된다. 초과 근무로 저녁 식사를 하는 경우 1만 5천 원까지 실비로 지원한다.'),
  ('평가', '인사 평가', '인사 평가는 매년 6월과 12월 두 번 실시한다. 목표 달성도 60%, 역량 평가 40%로 점수를 내며, 결과는 평가 후 2주 안에 본인에게 알린다.'),
  ('평가', '퇴사 절차', '퇴사를 원하는 직원은 퇴사일 30일 전까지 사직서를 제출한다. 퇴사 전에 업무 인수인계서를 작성하고 노트북, 출입증 등 회사 물품을 반납해야 한다.')
) as v(category, title, content)
where not exists (select 1 from public.data);

-- 5) 비슷한 규정 찾기 함수 (질문 벡터와 가까운 순서로 돌려줌)
create or replace function public.match_data(
  query_embedding extensions.vector(768),
  match_count int default 3
)
returns table (id bigint, category text, title text, content text, similarity float)
language sql stable
set search_path = public, extensions
as $$
  select d.id, d.category, d.title, d.content,
         1 - (d.embedding <=> query_embedding) as similarity
  from public.data d
  where d.embedding is not null
  order by d.embedding <=> query_embedding
  limit match_count;
$$;

-- 비밀 키(service_role)로만 부를 수 있게
revoke execute on function public.match_data from public, anon, authenticated;
grant execute on function public.match_data to service_role;

-- 확인: 18행, embedding 은 아직 비어 있음
-- select id, title, embedding is null as "벡터 없음" from public.data order by id;
