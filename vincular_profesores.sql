-- ============================================================
-- Vincula cuentas con profesores del horario, sin depender de tildes ni mayúsculas.
-- Ejecutar en el SQL Editor de Supabase. Es idempotente.
-- ============================================================
create extension if not exists unaccent with schema extensions;

-- 0. Corrección: la "A" delante de Yusdeny es la inicial de Álgebra, no parte del nombre
update public.staff       set professor = regexp_replace(professor, '^A\s+Yusdeny', 'Yusdeny') where professor ~ '^A\s+Yusdeny';
update public.assignments set professor = regexp_replace(professor, '^A\s+Yusdeny', 'Yusdeny') where professor ~ '^A\s+Yusdeny';

-- 1. Normalización: sin tildes (ñ→n), minúsculas, espacios simples
create or replace function public.norm_name(t text) returns text
language sql stable set search_path = public, extensions as $$
  select btrim(lower(regexp_replace(unaccent(coalesce(t, '')), '\s+', ' ', 'g')))
$$;

-- 2. Al crear o renombrar un perfil, enlaza solo si el nombre coincide con un profesor del horario
create or replace function public.auto_link_professor() returns trigger
language plpgsql security definer set search_path = public, extensions as $$
declare m text;
begin
  if new.professor_name is null or btrim(new.professor_name) = '' then
    select btrim(n) into m
    from public.staff s, unnest(string_to_array(s.professor, '/')) n
    where public.norm_name(n) = public.norm_name(new.full_name)
    order by (btrim(n) = unaccent(btrim(n)))   -- prefiere la grafía con tildes
    limit 1;
    if m is not null then new.professor_name := m; end if;
  end if;
  return new;
end $$;

drop trigger if exists auto_link_professor_trg on public.profiles;
create trigger auto_link_professor_trg
  before insert or update of full_name, professor_name on public.profiles
  for each row execute procedure public.auto_link_professor();

-- 3. Enlazar ahora las cuentas que ya existen
update public.profiles set professor_name = null where btrim(coalesce(professor_name, '')) = '';
update public.profiles set full_name = full_name;   -- dispara el trigger

-- 4. Informe: cuentas sin vincular
select p.email, p.full_name, p.role from public.profiles p
where p.professor_name is null order by p.full_name;

-- 5. Informe: profesores del horario que aún no tienen cuenta
select distinct on (public.norm_name(n)) btrim(n) as profesor_sin_cuenta
from public.staff s, unnest(string_to_array(s.professor, '/')) n
where btrim(n) <> ''
  and not exists (select 1 from public.profiles p where public.norm_name(p.professor_name) = public.norm_name(n))
order by public.norm_name(n), (btrim(n) = extensions.unaccent(btrim(n)));
