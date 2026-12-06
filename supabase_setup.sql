-- Run this in Supabase SQL Editor. It does not modify daily_usage or reserve_daily_call.

create table if not exists public.user_notes (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    title text not null,
    content text not null,
    note_type text not null default 'text',
    file_name text,
    storage_path text,
    created_at timestamptz not null default now()
);
create index if not exists user_notes_user_created_idx on public.user_notes(user_id, created_at desc);
alter table public.user_notes enable row level security;
drop policy if exists "read own notes" on public.user_notes;
drop policy if exists "insert own notes" on public.user_notes;
drop policy if exists "delete own notes" on public.user_notes;
create policy "read own notes" on public.user_notes for select to authenticated using (auth.uid() = user_id);
create policy "insert own notes" on public.user_notes for insert to authenticated with check (auth.uid() = user_id);
create policy "delete own notes" on public.user_notes for delete to authenticated using (auth.uid() = user_id);

create table if not exists public.chat_sessions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    title text not null default 'New conversation',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index if not exists chat_sessions_user_updated_idx on public.chat_sessions(user_id, updated_at desc);
alter table public.chat_sessions enable row level security;
drop policy if exists "read own chat sessions" on public.chat_sessions;
drop policy if exists "insert own chat sessions" on public.chat_sessions;
drop policy if exists "update own chat sessions" on public.chat_sessions;
drop policy if exists "delete own chat sessions" on public.chat_sessions;
create policy "read own chat sessions" on public.chat_sessions for select to authenticated using (auth.uid() = user_id);
create policy "insert own chat sessions" on public.chat_sessions for insert to authenticated with check (auth.uid() = user_id);
create policy "update own chat sessions" on public.chat_sessions for update to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "delete own chat sessions" on public.chat_sessions for delete to authenticated using (auth.uid() = user_id);

create table if not exists public.chat_messages (
    id uuid primary key default gen_random_uuid(),
    session_id uuid not null references public.chat_sessions(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    role text not null check (role in ('user','assistant')),
    content text not null,
    created_at timestamptz not null default now()
);
create index if not exists chat_messages_session_created_idx on public.chat_messages(session_id, created_at);
alter table public.chat_messages enable row level security;
drop policy if exists "read own chat messages" on public.chat_messages;
drop policy if exists "insert own chat messages" on public.chat_messages;
drop policy if exists "delete own chat messages" on public.chat_messages;
create policy "read own chat messages" on public.chat_messages for select to authenticated using (auth.uid() = user_id);
create policy "insert own chat messages" on public.chat_messages for insert to authenticated with check (
    auth.uid() = user_id and exists (
        select 1 from public.chat_sessions s where s.id = session_id and s.user_id = auth.uid()
    )
);
create policy "delete own chat messages" on public.chat_messages for delete to authenticated using (auth.uid() = user_id);

insert into storage.buckets (id, name, public)
values ('user-note-files', 'user-note-files', false)
on conflict (id) do nothing;
drop policy if exists "users upload own note files" on storage.objects;
drop policy if exists "users read own note files" on storage.objects;
drop policy if exists "users delete own note files" on storage.objects;
create policy "users upload own note files" on storage.objects for insert to authenticated
with check (bucket_id = 'user-note-files' and (storage.foldername(name))[1] = auth.uid()::text);
create policy "users read own note files" on storage.objects for select to authenticated
using (bucket_id = 'user-note-files' and (storage.foldername(name))[1] = auth.uid()::text);
create policy "users delete own note files" on storage.objects for delete to authenticated
using (bucket_id = 'user-note-files' and (storage.foldername(name))[1] = auth.uid()::text);
