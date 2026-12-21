-- 자기소개 데이터베이스 (벡터화용 구조)
-- Supabase 대시보드 > SQL Editor 에 통째로 붙여넣고 Run 하세요.
-- 회사 규정 챗봇(data 표)과는 별개입니다. 여러 번 실행해도 중복되지 않습니다.
--
-- 모든 표가 같은 모양: id, title, content, embedding
--   profile_basic       기본 정보 (이름, 생년월일, 키)
--   profile_education   학력, 전공
--   profile_hobby       취미
--   profile_role_model  롤모델
-- content 는 문장 하나만 읽어도 뜻이 통하게 "배중현의 ~는 ~이다" 형태로 씁니다 (검색이 잘 됨).
-- content 를 고쳐 다시 Run 하면 그 행의 embedding 이 비워져, 다시 벡터화할 대상이 됩니다.
--
-- 예전 구조의 표를 지우려면 아래 두 줄의 -- 를 지우고 실행하세요.
-- drop table if exists public.education, public.hobby, public.role_model, public.person;
-- drop table if exists public.profile;

-- 1) 벡터 기능(pgvector) 켜기
create extension if not exists vector with schema extensions;

-- 2) 표 만들기 (네 표 모두 같은 열)
create table if not exists public.profile_basic (
  id         bigint generated always as identity primary key,
  title      text not null unique,
  content    text not null,
  embedding  extensions.vector(768),        -- Gemini 임베딩 (768차원)
  created_at timestamptz not null default now()
);
create table if not exists public.profile_education  (like public.profile_basic including all);
create table if not exists public.profile_hobby      (like public.profile_basic including all);
create table if not exists public.profile_role_model (like public.profile_basic including all);

-- 3) RLS: 개인정보라 공개용 키(브라우저)로는 읽기, 쓰기 모두 막음.
--    벡터 저장은 비밀 키(service_role)로만. 대시보드에서는 그대로 보고 고칠 수 있습니다.
alter table public.profile_basic      enable row level security;
alter table public.profile_education  enable row level security;
alter table public.profile_hobby      enable row level security;
alter table public.profile_role_model enable row level security;
revoke all on public.profile_basic, public.profile_education, public.profile_hobby, public.profile_role_model
  from anon, authenticated;
grant select, update (embedding) on public.profile_basic, public.profile_education, public.profile_hobby, public.profile_role_model
  to service_role;

-- 4) 데이터 (같은 title 이 있으면 content 를 새 값으로, 내용이 바뀌었으면 embedding 을 비움)
insert into public.profile_basic (title, content) values
  ('이름',     '이름은 배중현이다.'),
  ('생년월일', '배중현은 2001년 7월 10일에 태어났다. 2001년생이고 생일은 7월 10일이다.'),
  ('키',       '배중현의 키는 177cm이다.')
on conflict (title) do update set
  content   = excluded.content,
  embedding = case when profile_basic.content is distinct from excluded.content then null else profile_basic.embedding end;

insert into public.profile_education (title, content) values
  ('전공', '배중현의 전공은 컴퓨터공학이다.'),
  ('학교', '배중현은 대구가톨릭대학교에서 컴퓨터공학을 공부했다.')
on conflict (title) do update set
  content   = excluded.content,
  embedding = case when profile_education.content is distinct from excluded.content then null else profile_education.embedding end;

insert into public.profile_hobby (title, content) values
  ('풋살', '배중현의 취미 중 하나는 풋살이다.'),
  ('게임', '배중현의 취미 중 하나는 게임이다.')
on conflict (title) do update set
  content   = excluded.content,
  embedding = case when profile_hobby.content is distinct from excluded.content then null else profile_hobby.embedding end;

-- 롤모델인 이유는 임의로 채운 값입니다. 내 생각에 맞게 바꾸세요.
insert into public.profile_role_model (title, content) values
  ('롤모델',      '배중현의 롤모델은 축구 선수 리오넬 메시이다.'),
  ('롤모델 이유', '배중현이 메시를 롤모델로 삼은 이유는, 메시가 어릴 때 성장 호르몬 결핍이라는 불리한 조건을 꾸준한 노력으로 이겨 내고 세계 최고의 선수가 되었기 때문이다.')
on conflict (title) do update set
  content   = excluded.content,
  embedding = case when profile_role_model.content is distinct from excluded.content then null else profile_role_model.embedding end;

-- 5) 네 표를 한꺼번에 검색하는 함수 (질문 벡터와 가까운 순서로 돌려줌)
create or replace function public.match_profile(
  query_embedding extensions.vector(768),
  match_count int default 3
)
returns table (source text, id bigint, title text, content text, similarity float)
language sql stable
set search_path = public, extensions
as $$
  select * from (
    select 'basic' as source, id, title, content, 1 - (embedding <=> query_embedding) as similarity
      from public.profile_basic where embedding is not null
    union all
    select 'education', id, title, content, 1 - (embedding <=> query_embedding)
      from public.profile_education where embedding is not null
    union all
    select 'hobby', id, title, content, 1 - (embedding <=> query_embedding)
      from public.profile_hobby where embedding is not null
    union all
    select 'role_model', id, title, content, 1 - (embedding <=> query_embedding)
      from public.profile_role_model where embedding is not null
  ) t
  order by similarity desc
  limit match_count;
$$;
revoke execute on function public.match_profile from public, anon, authenticated;
grant execute on function public.match_profile to service_role;

-- 6) 확인: 네 표 전체와 벡터화 여부
select 'basic' as source, id, title, content, embedding is not null as embedded from public.profile_basic
union all select 'education',  id, title, content, embedding is not null from public.profile_education
union all select 'hobby',      id, title, content, embedding is not null from public.profile_hobby
union all select 'role_model', id, title, content, embedding is not null from public.profile_role_model
order by source, id;
