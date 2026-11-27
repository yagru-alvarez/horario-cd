-- Ajustes de profesores. Idempotente: se puede ejecutar varias veces.

-- 1. Yusdeny: la "A" era la inicial de Álgebra Lineal, no parte del nombre
update public.staff       set professor = regexp_replace(professor, '^A\s+Yusdeny', 'Yusdeny') where professor ~ '^A\s+Yusdeny';
update public.assignments set professor = regexp_replace(professor, '^A\s+Yusdeny', 'Yusdeny') where professor ~ '^A\s+Yusdeny';

-- 2. Física (2.º año provincias, grupos 203, 204 y 205)
insert into public.staff (group_id, subject_code, professor)
select g, 'FIS', 'Leovanis Vega Serrano' from unnest(array['IDFT203','IDFT204','IDFT205']) g
on conflict (group_id, subject_code) do update set professor = excluded.professor;

-- Comprobación
select group_id, subject_code, professor from public.staff
where professor ilike '%Yusdeny%' or subject_code = 'FIS' order by 1, 2;
