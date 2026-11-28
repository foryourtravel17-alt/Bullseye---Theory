#!/usr/bin/env bash
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL is required}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MIGRATIONS="$ROOT/supabase/migrations"

psql "$DATABASE_URL" -v ON_ERROR_STOP=1 <<'SQL'
do $roles$
begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then create role anon nologin; end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then create role authenticated nologin; end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then create role service_role nologin; end if;
end
$roles$;

create schema if not exists auth;
create table if not exists auth.users (
  id uuid primary key,
  email text
);
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text
);
create or replace function auth.uid()
returns uuid
language sql
stable
as $uid$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$uid$;
create or replace function public.is_admin()
returns boolean
language sql
stable
as $admin$
  select coalesce(nullif(current_setting('app.is_admin', true), ''), 'false')::boolean
$admin$;

insert into auth.users(id,email) values
 ('11111111-1111-4111-8111-111111111111','student-a@example.invalid'),
 ('22222222-2222-4222-8222-222222222222','student-b@example.invalid')
on conflict (id) do nothing;
insert into public.profiles(id,full_name) values
 ('11111111-1111-4111-8111-111111111111','Student A'),
 ('22222222-2222-4222-8222-222222222222','Student B')
on conflict (id) do nothing;
  grant usage on schema auth to anon, authenticated;
  grant execute on function auth.uid() to anon, authenticated;
SQL

psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$MIGRATIONS/20261127193809_chart_drill_submissions.sql"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$MIGRATIONS/20261127194529_admin_chart_drill_review_rpc.sql"

psql "$DATABASE_URL" -v ON_ERROR_STOP=1 <<'SQL'
do $assertions$
begin
  if not (select relrowsecurity from pg_class where oid='public.chart_drill_submissions'::regclass) then
    raise exception 'RLS is not enabled on chart_drill_submissions';
  end if;
  if has_table_privilege('anon','public.chart_drill_submissions','SELECT') then
    raise exception 'anon unexpectedly has SELECT on chart_drill_submissions';
  end if;
  if not has_table_privilege('authenticated','public.chart_drill_submissions','INSERT') then
    raise exception 'authenticated is missing INSERT on chart_drill_submissions';
  end if;
  if has_function_privilege('anon','public.admin_list_chart_drill_submissions()','EXECUTE') then
    raise exception 'anon unexpectedly can execute admin chart drill RPC';
  end if;
  if not has_function_privilege('authenticated','public.admin_list_chart_drill_submissions()','EXECUTE') then
    raise exception 'authenticated cannot execute admin chart drill RPC';
  end if;
end
$assertions$;

insert into public.chart_drill_submissions(user_id,drill_number,answer_text)
values ('22222222-2222-4222-8222-222222222222',1,'seeded second-student answer')
on conflict (user_id,drill_number) do nothing;
SQL

# Authenticated students can submit only their own work.
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 <<'SQL'
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',false);
set role authenticated;
insert into public.chart_drill_submissions(user_id,drill_number,answer_text)
values ('11111111-1111-4111-8111-111111111111',1,'student A own answer');
SQL

if psql "$DATABASE_URL" -v ON_ERROR_STOP=1 >/dev/null 2>&1 <<'SQL'
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',false);
set role authenticated;
insert into public.chart_drill_submissions(user_id,drill_number,answer_text)
values ('22222222-2222-4222-8222-222222222222',2,'cross-user write must fail');
SQL
then
  echo "FAIL authenticated student wrote another student's submission"
  exit 1
else
  echo "PASS authenticated student cannot write another student's submission"
fi

visible="$(psql "$DATABASE_URL" -At -v ON_ERROR_STOP=1 <<'SQL'
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',false);
set role authenticated;
select count(*) from public.chart_drill_submissions;
SQL
)"
if [[ "$visible" != "1" ]]; then
  echo "FAIL student RLS expected one own row, got $visible"
  exit 1
fi
echo "PASS student can read only their own chart drill submission"

if psql "$DATABASE_URL" -v ON_ERROR_STOP=1 >/dev/null 2>&1 <<'SQL'
select set_config('app.is_admin','false',false);
set role authenticated;
select * from public.admin_list_chart_drill_submissions();
SQL
then
  echo "FAIL non-admin executed admin chart drill RPC"
  exit 1
else
  echo "PASS non-admin is rejected by admin chart drill RPC"
fi

admin_count="$(psql "$DATABASE_URL" -At -v ON_ERROR_STOP=1 <<'SQL'
select set_config('app.is_admin','true',false);
set role authenticated;
select count(*) from public.admin_list_chart_drill_submissions();
SQL
)"
if [[ "$admin_count" != "2" ]]; then
  echo "FAIL admin RPC expected two seeded/submitted rows, got $admin_count"
  exit 1
fi
echo "PASS admin RPC returns chart drill submissions only for admin context"
echo "Chart Drill migration integration checks passed."
