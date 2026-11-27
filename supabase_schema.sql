-- ============================================================
-- Horario FTE · UCI — esquema completo e IDEMPOTENTE
-- Ejecutar en el SQL Editor de Supabase. Sirve tanto para una base nueva
-- como para una que ya tenía la versión anterior (no borra datos).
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
-- Nombre con el que el profesor aparece en el horario (une su cuenta con sus turnos)
alter table public.profiles add column if not exists professor_name text;

-- 2. Asignaciones de horario
create table if not exists public.assignments (
  id bigint generated always as identity primary key,
  week text not null,
  group_id text not null,
  day text not null,
  turno int not null check (turno between 1 and 6),
  subject_code text,
  room text,
  professor text,          -- solo si un turno tiene un profesor distinto al asignado a la asignatura
  created_at timestamptz default now(),
  unique (week, group_id, day, turno)
);

-- 3. Profesor por (grupo, asignatura). group_id = '*' vale para todos los grupos.
create table if not exists public.staff (
  group_id text not null default '*',
  subject_code text not null,
  professor text not null,
  updated_at timestamptz default now(),
  primary key (group_id, subject_code)
);

-- Migra lo que se hubiera guardado en la tabla anterior (profesor por asignatura)
do $$
begin
  if to_regclass('public.professor_overrides') is not null then
    insert into public.staff (group_id, subject_code, professor)
    select '*', subject_code, professor from public.professor_overrides
    where coalesce(professor, '') <> ''
    on conflict do nothing;
  end if;
end $$;

-- 4. Solicitudes de profesores: 'afectacion' (no puede en ese turno) o 'cambio' (pide mover un turno)
create table if not exists public.requests (
  id bigint generated always as identity primary key,
  kind text not null check (kind in ('afectacion','cambio')),
  professor text,
  week text,
  day text,
  turno int check (turno between 1 and 6),   -- null = todo el día
  group_id text,
  note text not null,
  status text not null default 'abierta' check (status in ('abierta','atendida','rechazada')),
  created_by text,
  created_by_name text,
  created_at timestamptz default now(),
  response text,
  resolved_by text
);

-- 5. RLS: los usuarios autenticados solo LEEN. Toda escritura la hace la app con la clave
--    service_role (que va únicamente en los Secrets de Streamlit) y valida el rol/año allí.
alter table public.profiles enable row level security;
alter table public.assignments enable row level security;
alter table public.staff enable row level security;
alter table public.requests enable row level security;

drop policy if exists "Profiles read" on public.profiles;
create policy "Profiles read" on public.profiles for select to authenticated using (true);

drop policy if exists "Profiles update own" on public.profiles;
create policy "Profiles update own" on public.profiles
  for update to authenticated using (auth.uid() = id) with check (auth.uid() = id);

drop policy if exists "Assignments all" on public.assignments;
drop policy if exists "Assignments read" on public.assignments;
create policy "Assignments read" on public.assignments for select to authenticated using (true);

drop policy if exists "Staff read" on public.staff;
create policy "Staff read" on public.staff for select to authenticated using (true);

drop policy if exists "Requests read" on public.requests;
create policy "Requests read" on public.requests for select to authenticated using (true);

-- Evita que alguien se auto-asigne un rol más alto desde su propia sesión
create or replace function public.protect_role() returns trigger as $$
begin
  if new.role is distinct from old.role and auth.uid() is not null then
    raise exception 'Solo el administrador puede cambiar el rol';
  end if;
  return new;
end;
$$ language plpgsql security definer;

drop trigger if exists protect_role_trg on public.profiles;
create trigger protect_role_trg before update on public.profiles
  for each row execute procedure public.protect_role();

-- 6. Trigger: crear perfil automáticamente al registrarse
create or replace function public.handle_new_user()
returns trigger as $$
begin
  insert into public.profiles (id, email, full_name, role)
  values (new.id, new.email, coalesce(new.raw_user_meta_data->>'full_name', new.email), 'profesor')
  on conflict (id) do nothing;
  return new;
end;
$$ language plpgsql security definer;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();

-- ------------------------------------------------------------------
-- Permisos de la API. En proyectos nuevos de Supabase las tablas creadas por SQL
-- no concedían permisos a service_role y la app recibía "permission denied" (42501).
-- ------------------------------------------------------------------
grant usage on schema public to service_role, authenticated;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
grant select on public.profiles, public.assignments, public.staff, public.requests to authenticated;
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;

-- ------------------------------------------------------------------
-- SOLO si NO vas a configurar SUPABASE_SERVICE_KEY en los Secrets
-- (la app escribiría con la sesión del usuario): descomenta este bloque.
-- Es menos seguro: cualquier usuario autenticado podría escribir.
-- ------------------------------------------------------------------
-- create policy "Assignments write" on public.assignments for all to authenticated using (true) with check (true);
-- create policy "Staff write"       on public.staff       for all to authenticated using (true) with check (true);
-- create policy "Requests write"    on public.requests    for all to authenticated using (true) with check (true);
