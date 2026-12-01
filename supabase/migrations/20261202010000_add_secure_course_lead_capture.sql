create table if not exists public.course_leads (
  id uuid primary key default gen_random_uuid(),
  full_name text not null check (char_length(full_name) between 2 and 100),
  email text not null check (char_length(email) <= 254),
  whatsapp text,
  experience_level text not null default 'beginner' check (experience_level in ('beginner','some_experience','experienced')),
  learning_goal text,
  consent boolean not null default false check (consent = true),
  source text not null default 'website',
  campaign text,
  ip_hash text,
  created_at timestamptz not null default now()
);
create index if not exists course_leads_created_at_idx on public.course_leads (created_at desc);
create index if not exists course_leads_ip_hash_created_at_idx on public.course_leads (ip_hash, created_at desc);
alter table public.course_leads enable row level security;
revoke all on table public.course_leads from public, anon, authenticated, service_role;
grant select, insert on table public.course_leads to service_role;
create or replace function public.admin_list_course_leads()
returns table (
  id uuid, full_name text, email text, whatsapp text, experience_level text,
  learning_goal text, source text, campaign text, created_at timestamptz
)
language plpgsql security definer set search_path = public, pg_temp
as $$
begin
  if not public.is_admin() then raise exception 'Admin access required'; end if;
  return query
    select l.id,l.full_name,l.email,l.whatsapp,l.experience_level,l.learning_goal,l.source,l.campaign,l.created_at
    from public.course_leads l order by l.created_at desc limit 200;
end;
$$;
revoke all on function public.admin_list_course_leads() from public, anon;
grant execute on function public.admin_list_course_leads() to authenticated;
