-- Minimal imitation of the parts of Supabase the setup script relies on (for local testing only)
do $$ begin
  begin create role anon nologin; exception when duplicate_object then null; end;
  begin create role authenticated nologin; exception when duplicate_object then null; end;
  begin create role service_role nologin bypassrls; exception when duplicate_object then null; end;
end $$;
create schema auth; create schema extensions;
create table auth.users (instance_id uuid, id uuid primary key default gen_random_uuid(), aud varchar, role varchar, email text unique,
  encrypted_password text, email_confirmed_at timestamptz, raw_app_meta_data jsonb, raw_user_meta_data jsonb, created_at timestamptz,
  updated_at timestamptz, confirmation_token varchar, recovery_token varchar, email_change_token_new varchar, email_change varchar);
create table auth.identities (id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users on delete cascade,
  identity_data jsonb not null, provider text not null, provider_id text not null, last_sign_in_at timestamptz, created_at timestamptz,
  updated_at timestamptz, email text generated always as (lower(identity_data->>'email')) stored, unique(provider_id, provider));
create table auth.sessions (id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users on delete cascade);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true),'')::uuid $$;
create publication supabase_realtime;
grant usage on schema auth to authenticated, anon;
