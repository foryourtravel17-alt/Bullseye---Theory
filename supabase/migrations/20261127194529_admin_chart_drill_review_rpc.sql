-- Reconstructed from the production function definition and ACL metadata.
-- This migration version is already recorded as applied in production.
-- The RPC returns submission details only after the server-side admin check.

create or replace function public.admin_list_chart_drill_submissions()
returns table (
  user_id uuid,
  email text,
  full_name text,
  drill_number integer,
  answer_text text,
  submitted_at timestamptz,
  updated_at timestamptz
)
language plpgsql
security definer
set search_path to ''
as $function$
begin
  if not public.is_admin() then
    raise exception 'Admin access required' using errcode = '42501';
  end if;

  return query
  select
    s.user_id,
    u.email::text,
    coalesce(p.full_name, ''),
    s.drill_number,
    s.answer_text,
    s.submitted_at,
    s.updated_at
  from public.chart_drill_submissions s
  join auth.users u on u.id = s.user_id
  left join public.profiles p on p.id = s.user_id
  order by coalesce(p.full_name, ''), u.email, s.drill_number;
end;
$function$;

revoke all on function public.admin_list_chart_drill_submissions() from public, anon;
grant execute on function public.admin_list_chart_drill_submissions() to authenticated;
