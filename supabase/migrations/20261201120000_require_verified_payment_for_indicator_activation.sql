-- Require independent payment verification before an administrator can activate
-- the separate 365-day Bullseye indicator entitlement.
--
-- The public access-check Edge Function already requires is_active AND
-- payment_verified AND a future expiry. This migration aligns the admin RPC
-- with that same invariant so an inconsistent active/unverified row cannot be
-- written through the supported admin workflow.
--
-- No customer rows are read or modified by this migration.

begin;

create or replace function public.admin_set_indicator_access(
  target_user uuid,
  make_active boolean,
  verify_payment boolean default false,
  access_expires_at timestamptz default null
)
returns void
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_expiry timestamptz;
begin
  if not public.is_admin() then
    raise exception 'Admin access required' using errcode = '42501';
  end if;

  if not exists (select 1 from auth.users u where u.id = target_user) then
    raise exception 'Student account not found' using errcode = 'P0002';
  end if;

  if make_active and verify_payment is distinct from true then
    raise exception 'Independent payment verification is required before activation'
      using errcode = '22023';
  end if;

  if make_active and access_expires_at is null then
    v_expiry := now() + interval '365 days';
  elsif make_active and access_expires_at <= now() then
    raise exception 'Expiry must be in the future' using errcode = '22023';
  else
    v_expiry := access_expires_at;
  end if;

  insert into public.indicator_access as existing (
    user_id, is_active, payment_verified, activated_at, expires_at, updated_at
  )
  values (
    target_user, make_active, verify_payment,
    case when make_active then now() else null end,
    v_expiry, now()
  )
  on conflict (user_id) do update
  set is_active = excluded.is_active,
      payment_verified = excluded.payment_verified,
      activated_at = case
        when not excluded.is_active then null
        when existing.is_active and existing.payment_verified
          and existing.expires_at > now() then existing.activated_at
        else now()
      end,
      expires_at = excluded.expires_at,
      updated_at = now();
end;
$function$;

revoke all on function public.admin_set_indicator_access(uuid, boolean, boolean, timestamptz)
  from public, anon;
grant execute on function public.admin_set_indicator_access(uuid, boolean, boolean, timestamptz)
  to authenticated;

commit;
