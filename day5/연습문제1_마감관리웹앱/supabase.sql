-- 마감 관리 웹앱: deadlines 표 + RLS (도전 3, 4)
-- Supabase 대시보드 > SQL Editor 에 통째로 붙여넣고 Run 하세요.

-- 1) 표 만들기: 과목, 내용, 날짜, 완료
create table if not exists public.deadlines (
  id         bigint generated always as identity primary key,
  subject    text    not null check (char_length(subject) between 1 and 50),
  title      text    not null check (char_length(title)   between 1 and 200),
  due_date   date    not null,
  done       boolean not null default false,
  created_at timestamptz not null default now()
);

-- 2) RLS 켜기: 켜는 순간 규칙(policy)에 없는 일은 전부 막힙니다.
alter table public.deadlines enable row level security;

-- 3) 공개용 키(anon)가 할 수 있는 일만 열어 둡니다.
--    로그인이 없는 실습용이라 "주소와 공개용 키를 아는 사람은 함께 쓰는 목록"입니다.
--    - 읽기, 추가: 허용
--    - 수정: done(완료 체크) 열만 허용  → 남의 과목, 내용, 날짜를 바꿀 수 없음
--    - 삭제: 규칙이 없으므로 막힘       → 누가 목록을 통째로 지울 수 없음
revoke all on public.deadlines from anon;
grant select, insert on public.deadlines to anon;
grant update (done) on public.deadlines to anon;

drop policy if exists "anon read"   on public.deadlines;
drop policy if exists "anon insert" on public.deadlines;
drop policy if exists "anon check"  on public.deadlines;

create policy "anon read"   on public.deadlines for select to anon using (true);
create policy "anon insert" on public.deadlines for insert to anon with check (done = false);
create policy "anon check"  on public.deadlines for update to anon using (true) with check (true);

-- 확인: 아래 결과의 rowsecurity 가 true 여야 합니다.
-- select tablename, rowsecurity from pg_tables where tablename = 'deadlines';
