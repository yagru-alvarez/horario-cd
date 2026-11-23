# Horario CD La Habana

App Streamlit + Supabase Auth para planificar horarios de la carrera Ingeniería en Ciencias Informáticas (CD La Habana).

## Características

- Login real con Supabase Auth (email + contraseña)
- Roles: Vicedecano / Decana (admin), Coordinadores por año, Profesor (solo lectura)
- Admin crea usuarios y asigna contraseña inicial; ellos pueden cambiarla
- Precarga de secuencias del Horario tipo (S13–S17)
- Detección de colisiones de locales
- Exportación a Excel multi-hoja
- Persistencia en Supabase (o SQLite local para desarrollo)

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
├── data.py                # Semanas, grupos, frecuencias, locales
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
