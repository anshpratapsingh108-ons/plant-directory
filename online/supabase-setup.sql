-- =====================================================================
-- ONS Mechcon Contacts Directory - online database setup (Supabase)
--
-- How to run: Supabase dashboard -> SQL Editor -> New query -> paste this
-- whole file -> press Run. It is safe to run it again later.
-- Afterwards run supabase-first-admin.sql once to create the first admin.
-- =====================================================================

create extension if not exists pgcrypto with schema extensions;

-- ---------------------------------------------------------------------
-- Tables
-- ---------------------------------------------------------------------
create table if not exists public.profiles (
  id         uuid primary key references auth.users(id) on delete cascade,
  user_id    text not null unique check (user_id ~ '^[a-z0-9._-]{3,30}$'),
  full_name  text not null default '',
  role       text not null default 'staff' check (role in ('admin','editor','staff','viewer')),
  active     boolean not null default true,
  created_at timestamptz not null default now(),
  last_seen  timestamptz
);

create table if not exists public.plants (
  id         text primary key,
  name       text not null check (length(trim(name)) > 0),
  type       text check (type in ('g','p')),
  kind       text check (kind in ('ho','dl')),
  created_by text,
  updated_by text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.contacts (
  id          text primary key,
  plant_id    text not null references public.plants(id) on delete cascade,
  name        text not null check (length(trim(name)) > 0),
  designation text not null default '',
  dept        text not null default '',
  phone       text not null default '',
  email       text not null default '',
  remark      text not null default '',
  t           bigint,
  created_by  text,
  updated_by  text,
  updated_at  timestamptz not null default now()
);
create index if not exists contacts_plant_idx on public.contacts(plant_id);

create table if not exists public.settings (
  id         int primary key default 1 check (id = 1),
  data       jsonb not null default '{}'::jsonb,
  updated_by text,
  updated_at timestamptz not null default now()
);
insert into public.settings(id) values (1) on conflict do nothing;

create table if not exists public.activity (
  id        bigint generated always as identity primary key,
  at        timestamptz not null default now(),
  user_id   text,
  user_name text,
  role      text,
  action    text not null
);
create index if not exists activity_at_idx on public.activity(at desc);

-- ---------------------------------------------------------------------
-- Who is the signed-in person? (used by the rules below)
-- ---------------------------------------------------------------------
create or replace function public.my_role() returns text
language sql stable security definer set search_path = public as
$$ select p.role from public.profiles p where p.id = auth.uid() and p.active $$;

create or replace function public.my_user_id() returns text
language sql stable security definer set search_path = public as
$$ select p.user_id from public.profiles p where p.id = auth.uid() and p.active $$;

-- ---------------------------------------------------------------------
-- Access rules (row level security)
--   admin  : everything, manages members, sees the history
--   editor : add and edit
--   staff  : add only
--   viewer : look and search only
-- ---------------------------------------------------------------------
alter table public.profiles enable row level security;
alter table public.plants   enable row level security;
alter table public.contacts enable row level security;
alter table public.settings enable row level security;
alter table public.activity enable row level security;

drop policy if exists profiles_read on public.profiles;
create policy profiles_read on public.profiles for select to authenticated
  using (id = auth.uid() or public.my_role() = 'admin');

drop policy if exists plants_read on public.plants;
drop policy if exists plants_add on public.plants;
drop policy if exists plants_edit on public.plants;
drop policy if exists plants_del on public.plants;
create policy plants_read on public.plants for select to authenticated using (public.my_role() is not null);
create policy plants_add  on public.plants for insert to authenticated with check (public.my_role() in ('admin','editor','staff'));
create policy plants_edit on public.plants for update to authenticated using (public.my_role() in ('admin','editor')) with check (public.my_role() in ('admin','editor'));
create policy plants_del  on public.plants for delete to authenticated using (public.my_role() = 'admin');

drop policy if exists contacts_read on public.contacts;
drop policy if exists contacts_add on public.contacts;
drop policy if exists contacts_edit on public.contacts;
drop policy if exists contacts_del on public.contacts;
create policy contacts_read on public.contacts for select to authenticated using (public.my_role() is not null);
create policy contacts_add  on public.contacts for insert to authenticated with check (public.my_role() in ('admin','editor','staff'));
create policy contacts_edit on public.contacts for update to authenticated using (public.my_role() in ('admin','editor')) with check (public.my_role() in ('admin','editor'));
create policy contacts_del  on public.contacts for delete to authenticated using (public.my_role() = 'admin');

drop policy if exists settings_read on public.settings;
drop policy if exists settings_write on public.settings;
create policy settings_read  on public.settings for select to authenticated using (public.my_role() is not null);
create policy settings_write on public.settings for update to authenticated using (public.my_role() = 'admin') with check (public.my_role() = 'admin');

drop policy if exists activity_read on public.activity;
drop policy if exists activity_del on public.activity;
create policy activity_read on public.activity for select to authenticated using (public.my_role() = 'admin');
create policy activity_del  on public.activity for delete to authenticated using (public.my_role() = 'admin');

-- ---------------------------------------------------------------------
-- Automatic "who did it" stamps and the activity history
-- (the server writes these, so nobody can fake them)
-- ---------------------------------------------------------------------
create or replace function public.stamp() returns trigger
language plpgsql security definer set search_path = public as $$
declare who text := coalesce(public.my_user_id(), 'system');
begin
  if tg_op = 'INSERT' then new.created_by := who; end if;
  new.updated_by := who;
  new.updated_at := now();
  return new;
end $$;

drop trigger if exists plants_stamp on public.plants;
create trigger plants_stamp before insert or update on public.plants for each row execute function public.stamp();
drop trigger if exists contacts_stamp on public.contacts;
create trigger contacts_stamp before insert or update on public.contacts for each row execute function public.stamp();

create or replace function public.log_change() returns trigger
language plpgsql security definer set search_path = public as $$
declare
  p public.profiles;
  txt text;
  pn text;
  k text;
  chg text := '';
  rec record;
begin
  if coalesce(current_setting('app.bulk', true), '') = '1' then return null; end if;
  select * into p from public.profiles where id = auth.uid();
  if p.id is null then return null; end if;      -- changes made directly in the SQL editor are not logged

  if tg_table_name = 'contacts' then
    if tg_op = 'DELETE' then rec := old; else rec := new; end if;
    select name into pn from public.plants where id = rec.plant_id;
    if tg_op = 'DELETE' and pn is null then return null; end if;   -- removed together with its plant
    if tg_op = 'UPDATE' then
      if new.name        is distinct from old.name        then chg := chg || ', name ' || old.name || ' -> ' || new.name; end if;
      if new.designation is distinct from old.designation then chg := chg || ', designation ' || coalesce(nullif(old.designation,''),'-') || ' -> ' || coalesce(nullif(new.designation,''),'-'); end if;
      if new.dept        is distinct from old.dept        then chg := chg || ', department ' || coalesce(nullif(old.dept,''),'-') || ' -> ' || coalesce(nullif(new.dept,''),'-'); end if;
      if new.phone       is distinct from old.phone       then chg := chg || ', phone ' || coalesce(nullif(old.phone,''),'-') || ' -> ' || coalesce(nullif(new.phone,''),'-'); end if;
      if new.email       is distinct from old.email       then chg := chg || ', mail ' || coalesce(nullif(old.email,''),'-') || ' -> ' || coalesce(nullif(new.email,''),'-'); end if;
      if new.remark      is distinct from old.remark      then chg := chg || ', remark'; end if;
      if new.plant_id    is distinct from old.plant_id    then chg := chg || ', moved to another place'; end if;
      if chg = '' then return null; end if;
      chg := ' - changed ' || substr(chg, 3);
    end if;
    txt := case tg_op when 'INSERT' then 'Added contact ' when 'UPDATE' then 'Edited contact ' else 'Deleted contact ' end
           || rec.name || ' (' || coalesce(pn, '') || ')' || chg;
  else
    if tg_op = 'DELETE' then rec := old; else rec := new; end if;
    k := case rec.kind when 'ho' then 'head office' when 'dl' then 'dealer' else 'plant' end;
    if tg_op = 'UPDATE' then
      if new.name is distinct from old.name then chg := ' - renamed from ' || old.name; end if;
      if new.type is distinct from old.type then chg := chg || ' - client type changed'; end if;
      if chg = '' then return null; end if;
    end if;
    txt := case tg_op when 'INSERT' then 'Added ' when 'UPDATE' then 'Edited ' else 'Deleted ' end || k || ' ' || rec.name || chg;
  end if;

  insert into public.activity(user_id, user_name, role, action) values (p.user_id, p.full_name, p.role, left(txt, 500));
  return null;
end $$;

drop trigger if exists plants_log on public.plants;
create trigger plants_log after insert or update or delete on public.plants for each row execute function public.log_change();
drop trigger if exists contacts_log on public.contacts;
create trigger contacts_log after insert or update or delete on public.contacts for each row execute function public.log_change();

-- Company name, address, phone, mail or logo changed (admin only)
create or replace function public.log_settings() returns trigger
language plpgsql security definer set search_path = public as $$
declare p public.profiles; txt text;
begin
  select * into p from public.profiles where id = auth.uid();
  if p.id is null then return null; end if;
  if new.data is not distinct from old.data then return null; end if;
  txt := 'Company profile updated';
  if (new.data->>'logo') is distinct from (old.data->>'logo') then txt := txt || ' (logo changed)'; end if;
  insert into public.activity(user_id, user_name, role, action) values (p.user_id, p.full_name, p.role, txt);
  return null;
end $$;
drop trigger if exists settings_log on public.settings;
create trigger settings_log after update on public.settings for each row execute function public.log_settings();

-- ---------------------------------------------------------------------
-- Many changes at once (Excel import, starter lists, deleting a plant)
-- One line goes to the history instead of hundreds.
-- ---------------------------------------------------------------------
create or replace function public.bulk_save(
  p_plants jsonb default '[]', p_contacts jsonb default '[]',
  p_del_plants jsonb default '[]', p_del_contacts jsonb default '[]',
  p_label text default null)
returns void language plpgsql security definer set search_path = public as $$
declare
  r   text := public.my_role();
  p   public.profiles;
begin
  if r is null or r = 'viewer' then raise exception 'You are not allowed to do this' using errcode = '42501'; end if;
  if (jsonb_array_length(p_del_plants) + jsonb_array_length(p_del_contacts)) > 0 and r <> 'admin' then
    raise exception 'Only an admin can delete' using errcode = '42501';
  end if;
  if r = 'staff' and (
       exists (select 1 from public.plants pl   join jsonb_to_recordset(p_plants)   as x(id text) on x.id = pl.id)
    or exists (select 1 from public.contacts c  join jsonb_to_recordset(p_contacts) as x(id text) on x.id = c.id)) then
    raise exception 'Only an admin or editor can change existing entries' using errcode = '42501';
  end if;

  perform set_config('app.bulk', '1', true);

  insert into public.plants(id, name, type, kind)
  select x.id, x.name, x.type, x.kind from jsonb_to_recordset(p_plants) as x(id text, name text, type text, kind text)
  on conflict (id) do update set name = excluded.name, type = excluded.type, kind = excluded.kind;

  insert into public.contacts(id, plant_id, name, designation, dept, phone, email, remark, t)
  select x.id, x.plant_id, x.name, coalesce(x.designation,''), coalesce(x.dept,''), coalesce(x.phone,''), coalesce(x.email,''), coalesce(x.remark,''), x.t
  from jsonb_to_recordset(p_contacts) as x(id text, plant_id text, name text, designation text, dept text, phone text, email text, remark text, t bigint)
  on conflict (id) do update set plant_id = excluded.plant_id, name = excluded.name, designation = excluded.designation,
     dept = excluded.dept, phone = excluded.phone, email = excluded.email, remark = excluded.remark;

  delete from public.contacts where id in (select jsonb_array_elements_text(p_del_contacts));
  delete from public.plants   where id in (select jsonb_array_elements_text(p_del_plants));

  perform set_config('app.bulk', '0', true);

  if p_label is not null and length(trim(p_label)) > 0 then
    select * into p from public.profiles where id = auth.uid();
    insert into public.activity(user_id, user_name, role, action) values (p.user_id, p.full_name, p.role, left(p_label, 500));
  end if;
end $$;

-- ---------------------------------------------------------------------
-- Sign-in note, and a cheap "did anything change?" check
-- ---------------------------------------------------------------------
create or replace function public.note_sign_in() returns void
language plpgsql security definer set search_path = public as $$
declare p public.profiles;
begin
  select * into p from public.profiles where id = auth.uid() and active;
  if p.id is null then return; end if;
  update public.profiles set last_seen = now() where id = p.id;
  insert into public.activity(user_id, user_name, role, action) values (p.user_id, p.full_name, p.role, 'Signed in');
end $$;

create or replace function public.sync_state() returns jsonb
language sql stable security definer set search_path = public as $$
  select case when public.my_role() is null then null else jsonb_build_object(
    'p', (select count(*) from public.plants),   'pm', (select max(updated_at) from public.plants),
    'c', (select count(*) from public.contacts), 'cm', (select max(updated_at) from public.contacts),
    's', (select updated_at from public.settings where id = 1),
    'r', public.my_role()) end
$$;

-- ---------------------------------------------------------------------
-- Members (only an admin can use these)
-- ---------------------------------------------------------------------
create or replace function public._member_email(p_user text) returns text
language sql immutable as $$ select p_user || '@ons-directory.invalid' $$;

create or replace function public._create_member(p_user text, p_name text, p_pw text, p_role text)
returns uuid language plpgsql security definer set search_path = public, extensions as $$
declare v_id uuid := gen_random_uuid(); v_email text;
begin
  if p_user is null or p_user !~ '^[a-z0-9._-]{3,30}$' then
    raise exception 'User ID must be 3 to 30 characters: small letters, numbers, dot, dash or underscore';
  end if;
  if p_role is null or p_role not in ('admin','editor','staff','viewer') then raise exception 'Choose a valid role'; end if;
  if p_pw is null or length(p_pw) < 8 or p_pw !~ '[A-Za-z]' or p_pw !~ '[0-9]' then
    raise exception 'Use at least 8 characters, with letters and numbers';
  end if;
  if exists (select 1 from public.profiles where user_id = p_user) then raise exception 'This User ID is already in use'; end if;
  v_email := public._member_email(p_user);

  insert into auth.users (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
                          raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
                          confirmation_token, recovery_token, email_change_token_new, email_change)
  values ('00000000-0000-0000-0000-000000000000', v_id, 'authenticated', 'authenticated', v_email,
          crypt(p_pw, gen_salt('bf')), now(),
          '{"provider":"email","providers":["email"]}'::jsonb, '{}'::jsonb, now(), now(), '', '', '', '');

  insert into auth.identities (id, user_id, identity_data, provider, provider_id, last_sign_in_at, created_at, updated_at)
  values (gen_random_uuid(), v_id, jsonb_build_object('sub', v_id::text, 'email', v_email, 'email_verified', true),
          'email', v_id::text, now(), now(), now());

  insert into public.profiles(id, user_id, full_name, role) values (v_id, p_user, coalesce(trim(p_name), ''), p_role);
  return v_id;
end $$;

create or replace function public._log_admin(p_text text) returns void
language plpgsql security definer set search_path = public as $$
declare p public.profiles;
begin
  select * into p from public.profiles where id = auth.uid();
  insert into public.activity(user_id, user_name, role, action) values (p.user_id, p.full_name, p.role, left(p_text, 500));
end $$;

create or replace function public.create_member(p_user text, p_name text, p_pw text, p_role text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if public.my_role() is distinct from 'admin' then raise exception 'Only an admin can do this' using errcode = '42501'; end if;
  perform public._create_member(lower(trim(p_user)), p_name, p_pw, p_role);
  perform public._log_admin('Added member ' || lower(trim(p_user)) || ' (' || p_role || ')');
end $$;

create or replace function public.reset_member_password(p_user text, p_pw text) returns void
language plpgsql security definer set search_path = public, extensions as $$
declare v_id uuid;
begin
  if public.my_role() is distinct from 'admin' then raise exception 'Only an admin can do this' using errcode = '42501'; end if;
  if p_pw is null or length(p_pw) < 8 or p_pw !~ '[A-Za-z]' or p_pw !~ '[0-9]' then
    raise exception 'Use at least 8 characters, with letters and numbers';
  end if;
  select id into v_id from public.profiles where user_id = p_user;
  if v_id is null then raise exception 'No such member'; end if;
  update auth.users set encrypted_password = crypt(p_pw, gen_salt('bf')), updated_at = now() where id = v_id;
  delete from auth.sessions where user_id = v_id;
  perform public._log_admin('Reset password for ' || p_user);
end $$;

create or replace function public.set_member_active(p_user text, p_active boolean) returns void
language plpgsql security definer set search_path = public as $$
declare v public.profiles;
begin
  if public.my_role() is distinct from 'admin' then raise exception 'Only an admin can do this' using errcode = '42501'; end if;
  select * into v from public.profiles where user_id = p_user;
  if v.id is null then raise exception 'No such member'; end if;
  if not p_active and v.role = 'admin' and not exists (select 1 from public.profiles where role = 'admin' and active and id <> v.id) then
    raise exception 'At least one admin must stay active';
  end if;
  update public.profiles set active = p_active where id = v.id;
  if not p_active then delete from auth.sessions where user_id = v.id; end if;
  perform public._log_admin((case when p_active then 'Enabled member ' else 'Disabled member ' end) || p_user);
end $$;

create or replace function public.set_member_role(p_user text, p_role text) returns void
language plpgsql security definer set search_path = public as $$
declare v public.profiles;
begin
  if public.my_role() is distinct from 'admin' then raise exception 'Only an admin can do this' using errcode = '42501'; end if;
  if p_role not in ('admin','editor','staff','viewer') then raise exception 'Choose a valid role'; end if;
  select * into v from public.profiles where user_id = p_user;
  if v.id is null then raise exception 'No such member'; end if;
  if v.role = 'admin' and p_role <> 'admin' and not exists (select 1 from public.profiles where role = 'admin' and active and id <> v.id) then
    raise exception 'At least one admin must stay active';
  end if;
  update public.profiles set role = p_role where id = v.id;
  perform public._log_admin('Changed role of ' || p_user || ' to ' || p_role);
end $$;

create or replace function public.remove_member(p_user text) returns void
language plpgsql security definer set search_path = public as $$
declare v public.profiles;
begin
  if public.my_role() is distinct from 'admin' then raise exception 'Only an admin can do this' using errcode = '42501'; end if;
  select * into v from public.profiles where user_id = p_user;
  if v.id is null then raise exception 'No such member'; end if;
  if v.id = auth.uid() then raise exception 'You cannot remove yourself'; end if;
  if v.role = 'admin' and not exists (select 1 from public.profiles where role = 'admin' and active and id <> v.id) then
    raise exception 'At least one admin must stay active';
  end if;
  perform public._log_admin('Removed member ' || p_user);
  delete from auth.users where id = v.id;
end $$;

-- The very first admin. Run once from the SQL editor (see supabase-first-admin.sql).
create or replace function public.bootstrap_admin(p_user text, p_name text, p_pw text) returns text
language plpgsql security definer set search_path = public as $$
begin
  if exists (select 1 from public.profiles where role = 'admin') then raise exception 'An admin already exists'; end if;
  perform public._create_member(lower(trim(p_user)), p_name, p_pw, 'admin');
  return 'Admin ' || lower(trim(p_user)) || ' created. You can now log in to the directory.';
end $$;

-- If every admin has forgotten the password: run supabase-recover-admin.sql in the SQL Editor.
create or replace function public.recover_member(p_user text, p_pw text) returns text
language plpgsql security definer set search_path = public, extensions as $$
declare v public.profiles;
begin
  if p_pw is null or length(p_pw) < 8 or p_pw !~ '[A-Za-z]' or p_pw !~ '[0-9]' then
    raise exception 'Password must be at least 8 characters with letters and numbers';
  end if;
  select * into v from public.profiles where user_id = lower(trim(p_user));
  if v.id is null then raise exception 'No such member'; end if;
  update auth.users set encrypted_password = crypt(p_pw, gen_salt('bf')), updated_at = now() where id = v.id;
  update public.profiles set active = true where id = v.id;
  delete from auth.sessions where user_id = v.id;
  return 'Password reset for ' || v.user_id || '. You can log in now.';
end $$;

-- ---------------------------------------------------------------------
-- Permissions: only signed-in members can reach anything
-- ---------------------------------------------------------------------
revoke all on all tables in schema public from anon;
revoke all on all functions in schema public from public, anon;
grant usage on schema public to authenticated;
grant select on public.profiles to authenticated;
grant select, insert, update, delete on public.plants, public.contacts to authenticated;
grant select, update on public.settings to authenticated;
grant select, delete on public.activity to authenticated;
grant execute on function
  public.my_role(), public.my_user_id(), public.bulk_save(jsonb, jsonb, jsonb, jsonb, text), public.note_sign_in(),
  public.sync_state(), public.create_member(text, text, text, text), public.reset_member_password(text, text),
  public.set_member_active(text, boolean), public.set_member_role(text, text), public.remove_member(text)
  to authenticated;
revoke all on function public._create_member(text, text, text, text), public._log_admin(text), public.bootstrap_admin(text, text, text), public.recover_member(text, text) from public, anon, authenticated;

-- ---------------------------------------------------------------------
-- Live updates: let every open screen hear about changes
-- ---------------------------------------------------------------------
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    begin alter publication supabase_realtime add table public.plants;   exception when duplicate_object then null; end;
    begin alter publication supabase_realtime add table public.contacts; exception when duplicate_object then null; end;
    begin alter publication supabase_realtime add table public.settings; exception when duplicate_object then null; end;
    begin alter publication supabase_realtime add table public.activity; exception when duplicate_object then null; end;
  end if;
end $$;
