# Horario FTE · UCI

App Streamlit + Supabase Auth para planificar horarios de la carrera Ingeniería en Ciencias Informáticas (CD La Habana).

## Características

- Login real con Supabase Auth (email + contraseña)
- Roles: Vicedecano / Decana (admin), Coordinadores por año, Profesor (solo lectura)
- Admin crea usuarios y asigna contraseña inicial; ellos pueden cambiarla
- Precarga de secuencias del Horario tipo (S13–S17)
- Detección de colisiones de locales
- Exportación a Excel multi-hoja
- Persistencia en Supabase (o SQLite local para desarrollo)

## Novedades de esta versión

- **Persistencia corregida.** Los datos se leen/escriben con la clave `service_role` (solo en el servidor). Antes se usaba
  un cliente anónimo y la RLS (`to authenticated`) bloqueaba lecturas y escrituras, y el perfil del usuario no se leía
  (todos entraban como «profesor»). Pestaña **🔧 Estado** → *Ejecutar diagnóstico* comprueba escribir/leer/borrar.
- Si `USE_LOCAL_DB` falta en los Secrets, ya **no** cae en SQLite: usa Supabase si hay URL y clave.
- **Datos desde los Excel**: `schedule_data.json` se genera con `python tools/build_schedule_data.py <carpeta_xlsx>`
  (EF1 y SN intercambiados en 1.er año; EF1 = S13). Frecuencias y secuencias coinciden en las 20 combinaciones año×semana.
- **Grupos**: 1.er año Habana (IDFT101/102) martes; 2.º Habana (201/202), 3.º (301) y 4.º (401) miércoles;
  2.º Provincias (203/204/205) lunes a viernes, solo S13–S15.
- **Guardado automático** en Planificar: cada cambio de asignatura, local o profesor se guarda al instante; al elegir la
  asignatura se carga el profesor asignado y se propone un local libre. El selector de profesor lista primero el asignado,
  luego sugeridos y el resto, y admite escribir un nombre nuevo. ⬆️⬇️ mueve el turno completo.
- **Dosificación semanal**: cada asignatura tiene un total de turnos por semana y por grupo (se puede mover entre días);
  exceder el total se rechaza (solo vicedecano/decana pueden autorizar una excepción).
- **Turnos predefinidos** (3.er año): el miércoles 9/12 (S14) los turnos 1-2 son AC y el 16/12 (S15) los turnos 1-2 son ED2.
  Nadie los cambia ni los mueve desde la app (ni coordinador ni administrador); el local y el profesor sí se ajustan.
  Se definen en `OVERRIDES` y `LOCKED` de `tools/build_schedule_data.py`.
- **Pestaña Profesores**: lista todo par grupo–asignatura con turnos en S13–S17 **y** los que ya tienen profesor aunque
  ya no se impartan (columna Semanas); filtros Todos / Sin profesor / Con profesor y búsqueda. 2.º provincias: S15 mar/jue
  lleva EF3 (decisión del vicedecano).
- **Rehacer un grupo**: barra lateral → «Rehacer un grupo desde la precarga» reemplaza lo de ese grupo y semana por la
  secuencia predefinida (necesario tras cambiar una dosificación en un grupo ya cargado).
- **Precarga variable**: respeta la dosificación; evita la misma asignatura en turnos 3 y 4 (almuerzo); evita
  colisiones de local; nunca pisa lo editado. Todo se puede reordenar después.
- **Profesores** por (grupo, asignatura) en la tabla `staff`, tomados del horario de la semana 12. Lo no operativo queda
  «❗ sin profesor» hasta que coordinador, vicedecano o decana lo asignen (se propaga a todas las semanas).
- **Alertas**: colisión de local, profesor en dos asignaturas a la vez, afectaciones, turnos sin profesor, dosificación.
  Misma asignatura + mismo local/profesor a la misma hora = clase conjunta (no es colisión).
- **Profesores**: vista semanal, «Mi nombre en el horario», reportar afectaciones y solicitar cambios (pestaña Solicitudes).
- Cada coordinador solo edita su año (validado también al guardar).

### Actualizar un despliegue existente

1. En Supabase → SQL Editor, ejecuta **`supabase_schema.sql`** completo (idempotente: no borra datos; migra
   `professor_overrides` a `staff`).
2. Secrets de Streamlit: `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_KEY`; quita `USE_LOCAL_DB` o ponlo en `"false"`.
3. Sube los cambios a GitHub. Entra como vicedecano → **Cargar profesores de la semana 12** → **Precargar S13–S17**
   → pestaña **🔧 Estado** para confirmar.

---

## Paso a paso – Despliegue

### 1. Crear proyecto en Supabase

1. Ve a [https://supabase.com](https://supabase.com) → New project.
2. Anota:
   - **Project URL** → `SUPABASE_URL`
   - **anon / public key** → `SUPABASE_KEY`
   - **service_role key** → `SUPABASE_SERVICE_KEY` (Settings → API)

### 2. Ejecutar el esquema SQL

En el SQL Editor de Supabase pega y ejecuta el contenido de `supabase_schema.sql`.

### 3. Crear tu usuario admin (primera vez)

Opción A – Desde el Dashboard de Supabase:
1. Authentication → Users → Add user
2. Pon tu email + una contraseña temporal
3. Luego en Table Editor → `profiles` edita el registro y pon `role = vicedecano`

Opción B – Después de desplegar la app (con SERVICE_KEY configurada) usa la pestaña **Usuarios**.

### 4. Subir a GitHub

```bash
# En tu máquina
mkdir -p /home/limonta/dev/projects
cd /home/limonta/dev/projects
# Copia aquí la carpeta horario_app (o clona el repo)

cd horario_app
git init
git add .
git commit -m "Horario CD La Habana – primera versión"
# Crea repo vacío en GitHub y luego:
git remote add origin https://github.com/TU_USUARIO/horario-cd.git
git branch -M main
git push -u origin main
```

### 5. Desplegar en Streamlit Community Cloud

1. Ve a [https://share.streamlit.io](https://share.streamlit.io)
2. New app → selecciona el repo → Main file: `app.py`
3. En **Advanced settings → Secrets** pega:

```toml
SUPABASE_URL = "https://xxxxxxxx.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."          # anon key
SUPABASE_SERVICE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."  # service_role
USE_LOCAL_DB = "false"
```

4. Deploy.

### 6. Primer acceso

1. Entra con el email/contraseña del admin.
2. Ve a la pestaña **Usuarios** y crea las cuentas de los coordinadores (email + contraseña inicial + rol).
3. Entrégales las credenciales; ellos pueden cambiar la contraseña desde la barra lateral.

---

## Desarrollo local

```bash
cd horario_app
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Crea .env
cp .env.example .env
# Edita .env con tus claves (o deja USE_LOCAL_DB=true para probar sin Supabase)

streamlit run app.py
```

---

## Estructura

```
horario_app/
├── app.py                 # Streamlit + rutas login / app
├── auth.py                # Supabase Auth + gestión de usuarios
├── data.py                # Semanas, grupos, asignaturas (lee schedule_data.json)
├── config.py              # Secrets/entorno y elección de backend
├── logic.py               # Colisiones, profesores, afectaciones (lógica pura)
├── schedule_data.json     # Generado desde los Excel
├── tools/build_schedule_data.py
├── db.py                  # Persistencia (Supabase / SQLite)
├── preload.py             # Precarga desde Horario tipo
├── export_xlsx.py         # Exportación Excel
├── supabase_schema.sql    # Esquema a ejecutar en Supabase
├── requirements.txt
├── .env.example
└── README.md
```

## Roles

| Rol | Puede editar | Años visibles |
|-----|--------------|---------------|
| vicedecano / decana | Sí (admin) | Todos |
| coord_1 … coord_4 | Sí | Solo su año |
| profesor | No | Todos |

---

Cualquier duda: revisa los logs de Streamlit Cloud o la consola de Supabase (Auth → Users / Table Editor).
