-- ============================================================
-- Schema completo para Horario CD La Habana
-- Ejecutar en el SQL Editor de Supabase
-- ============================================================

-- 1. Perfiles (ligado a auth.users)
create table if not exists public.profiles (
  id uuid references auth.users on delete cascade primary key,
  email text,
  full_name text,
  role text not null default 'profesor'
    check (role in ('vicedecano','decana','coord_1','coord_2','coord_3','coord_4','profesor')),
  created_at timestamptz default now()
);

-- 2. Asignaciones de horario
create table if not exists public.assignments (
  id bigint generated always as identity primary key,
  week text not null,
  group_id text not null,
  day text not null,
  turno int not null check (turno between 1 and 6),
  subject_code text,
  room text,
  professor text,
  created_at timestamptz default now(),
  unique (week, group_id, day, turno)
);

-- 3. Overrides de profesores
create table if not exists public.professor_overrides (
  subject_code text primary key,
  professor text not null,
  updated_at timestamptz default now()
);

-- 4. RLS
alter table public.profiles enable row level security;
alter table public.assignments enable row level security;
alter table public.professor_overrides enable row level security;

-- Perfiles: cada uno ve el suyo; admin ve todos (simplificado: todos autenticados leen)
create policy "Profiles read" on public.profiles
  for select to authenticated using (true);

create policy "Profiles update own" on public.profiles
  for update to authenticated using (auth.uid() = id);

-- Assignments: lectura para autenticados, escritura para autenticados
-- (el control fino de rol se hace en la app)
create policy "Assignments all" on public.assignments
  for all to authenticated using (true) with check (true);

create policy "Overrides all" on public.professor_overrides
  for all to authenticated using (true) with check (true);

-- 5. Trigger: crear perfil automáticamente al registrarse (opcional)
create or replace function public.handle_new_user()
returns trigger as $$
begin
  insert into public.profiles (id, email, full_name, role)
  values (new.id, new.email, coalesce(new.raw_user_meta_data->>'full_name', new.email), 'profesor');
  return new;
end;
$$ language plpgsql security definer;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();
