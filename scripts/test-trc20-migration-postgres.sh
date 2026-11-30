#!/usr/bin/env bash
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL must point to a disposable local PostgreSQL database}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# Build a disposable minimal Supabase-like schema. All migrations and checks run
# only inside the local PostgreSQL service used by GitHub Actions.
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 <<'SQL'
do $roles$
begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then
    execute 'create role anon nologin';
  end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then
    execute 'create role authenticated nologin';
  end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then
    execute 'create role service_role nologin bypassrls';
  elsif not (select rolbypassrls from pg_roles where rolname = 'service_role') then
    execute 'alter role service_role bypassrls';
  end if;
end;
$roles$;

create schema auth;
create table auth.users (id uuid primary key, email text unique);
create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null default ''
);
create table public.course_access (
  user_id uuid primary key references auth.users(id) on delete cascade,
  is_active boolean not null default false,
  payment_verified boolean not null default false,
  activated_at timestamptz,
  expires_at timestamptz,
  updated_at timestamptz not null default now()
);
create function public.is_admin()
returns boolean language sql stable
as $$ select true $$;

alter table public.course_access enable row level security;
grant usage on schema public, auth to anon, authenticated, service_role;
grant select, insert, update on public.course_access to service_role;
grant select on auth.users, public.profiles to authenticated, service_role;
SQL

# Apply the historical schema and the deliberately inert historical version,
# then the current retirement + manual-only entitlement migrations in order.
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f supabase/migrations/20261102170543_add_automatic_trc20_payment_orders.sql
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f supabase/migrations/20261102170555_set_course_access_validity_85_days.sql
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f supabase/migrations/20261113140000_add_indicator_membership_365d.sql
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f supabase/migrations/20261126101546_retire_automatic_trc20_settlement.sql
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f supabase/migrations/20261126110000_manual_indicator_entitlements.sql
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f supabase/migrations/20261201120000_require_verified_payment_for_indicator_activation.sql

psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 <<'SQL'
insert into auth.users(id, email) values
  ('00000000-0000-4000-8000-000000000001', 'student-one@example.test'),
  ('00000000-0000-4000-8000-000000000002', 'student-two@example.test');
insert into public.profiles(id, full_name)
select id, 'Test Student' from auth.users;

-- Verify all legacy payment APIs and tables are inaccessible to browser/service roles.
do $retired$
declare role_name text; table_name text;
begin
  foreach table_name in array array['payment_orders','payment_transactions','payment_review_events'] loop
    if not (select relrowsecurity from pg_class where oid=('public.' || table_name)::regclass) then
      raise exception 'RLS must remain enabled on %', table_name;
    end if;
    foreach role_name in array array['anon','authenticated','service_role'] loop
      if has_table_privilege(role_name, 'public.' || table_name, 'SELECT')
         or has_table_privilege(role_name, 'public.' || table_name, 'INSERT')
         or has_table_privilege(role_name, 'public.' || table_name, 'UPDATE')
         or has_table_privilege(role_name, 'public.' || table_name, 'DELETE') then
        raise exception 'Retired payment table % is still accessible to %', table_name, role_name;
      end if;
    end loop;
  end loop;
  if has_function_privilege('service_role',
       'public.finalize_trc20_payment(uuid,text,numeric,text,text,text,timestamptz,bigint)', 'EXECUTE') then
    raise exception 'service_role must not execute the retired payment finalizer';
  end if;
end;
$retired$;

-- A legacy order table may remain for historical compatibility, but indicator
-- must never become an online payment plan in its old course/premium contract.
do $no_indicator_checkout$
begin
  begin
    insert into public.payment_orders (
      user_id, plan_code, inr_amount_paise, access_days, usdt_inr_rate,
      usdt_amount_atomic, destination_wallet, token_contract, network,
      quote_source, quote_observed_at, expires_at
    ) values (
      '00000000-0000-4000-8000-000000000001', 'indicator', 999900, 365, 83.5,
      12500004, 'TF8aiK6Q8kboLBcaHtckapVpsEQyR3oWwV',
      'TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t', 'TRON_MAINNET_TRC20',
      'test_fixture', now(), now() + interval '20 minutes'
    );
    raise exception 'Indicator online checkout unexpectedly accepted an order';
  exception when check_violation then
    raise notice 'PASS: indicator online order rejected by legacy product constraint';
  end;
end;
$no_indicator_checkout$;

-- Indicator table is isolated, RLS-enabled, readable only by the entitlement
-- Edge Function's service role, and mutable only through admin RPC.
do $manual_contract$
begin
  if not (select relrowsecurity from pg_class where oid='public.indicator_access'::regclass) then
    raise exception 'Indicator entitlement table must have RLS enabled';
  end if;
  if has_table_privilege('anon','public.indicator_access','SELECT')
     or has_table_privilege('authenticated','public.indicator_access','SELECT')
     or has_table_privilege('anon','public.indicator_access','INSERT')
     or has_table_privilege('authenticated','public.indicator_access','UPDATE') then
    raise exception 'Browser roles must not access indicator entitlement rows directly';
  end if;
  if not has_table_privilege('service_role','public.indicator_access','SELECT')
     or has_table_privilege('service_role','public.indicator_access','INSERT')
     or has_table_privilege('service_role','public.indicator_access','UPDATE') then
    raise exception 'Service role must have read-only entitlement lookup';
  end if;
  if has_function_privilege('anon','public.admin_set_indicator_access(uuid,boolean,boolean,timestamptz)','EXECUTE')
     or not has_function_privilege('authenticated','public.admin_set_indicator_access(uuid,boolean,boolean,timestamptz)','EXECUTE')
     or has_function_privilege('anon','public.admin_list_indicator_members()','EXECUTE')
     or not has_function_privilege('authenticated','public.admin_list_indicator_members()','EXECUTE') then
    raise exception 'Indicator admin RPC grants are not restricted to authenticated users';
  end if;
end;
$manual_contract$;

-- The RPC must reject an active grant unless payment verification is true.
set role authenticated;
do $reject_unverified$
begin
  begin
    perform public.admin_set_indicator_access(
      '00000000-0000-4000-8000-000000000001', true, false, null
    );
    raise exception 'Unverified indicator activation unexpectedly succeeded';
  exception when sqlstate '22023' then
    raise notice 'PASS: unverified indicator activation rejected';
  end;
end;
$reject_unverified$;
select public.admin_set_indicator_access(
  '00000000-0000-4000-8000-000000000001', true, true, null
);
reset role;

do $verified_grant$
begin
  if not exists (
    select 1 from public.indicator_access
    where user_id='00000000-0000-4000-8000-000000000001'
      and is_active and payment_verified
      and expires_at between now() + interval '364 days' and now() + interval '366 days'
  ) then
    raise exception 'Verified admin grant did not create a 365-day indicator entitlement';
  end if;
  if exists (select 1 from public.course_access where user_id='00000000-0000-4000-8000-000000000001') then
    raise exception 'Indicator grant must never create course access';
  end if;
end;
$verified_grant$;

-- Explicit revocation must remove active access; a separate re-grant remains
-- possible only after verification is checked again.
set role authenticated;
select public.admin_set_indicator_access(
  '00000000-0000-4000-8000-000000000001', false, false, null
);
reset role;

do $revocation$
begin
  if exists (select 1 from public.indicator_access
             where user_id='00000000-0000-4000-8000-000000000001' and is_active) then
    raise exception 'Admin revocation did not deactivate indicator access';
  end if;
end;
$revocation$;

select count(*) from public.admin_list_indicator_members();
SQL

echo "PASS: retired payment routes, manual-only indicator entitlement, verified admin activation, revocation and course separation."
