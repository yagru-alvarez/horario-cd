"""
Autenticación con Supabase Auth.
- Login / logout
- Cambio de contraseña
- Gestión de usuarios (solo admin, con service_role key)
"""

import os
import streamlit as st
from supabase import create_client, Client
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_KEY", "")          # anon / public
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")  # service_role (solo backend)

# Roles válidos
VALID_ROLES = ["vicedecano", "decana", "coord_1", "coord_2", "coord_3", "coord_4", "profesor"]

ROLE_LABELS = {
    "vicedecano": "Vicedecano de Formación (Admin)",
    "decana": "Decana (Admin)",
    "coord_1": "Coordinador 1er año",
    "coord_2": "Coordinador 2do año",
    "coord_3": "Coordinador 3er año",
    "coord_4": "Coordinador 4to año",
    "profesor": "Profesor",
}

ROLE_YEARS = {
    "vicedecano": [1, 2, 3, 4],
    "decana": [1, 2, 3, 4],
    "coord_1": [1],
    "coord_2": [2],
    "coord_3": [3],
    "coord_4": [4],
    "profesor": [1, 2, 3, 4],
}


def get_supabase() -> Optional[Client]:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        return None
    return create_client(SUPABASE_URL, SUPABASE_ANON_KEY)


def get_admin_client() -> Optional[Client]:
    """Cliente con service_role para crear usuarios."""
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        return None
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def is_configured() -> bool:
    return bool(SUPABASE_URL and SUPABASE_ANON_KEY)


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------
def init_session():
    if "user" not in st.session_state:
        st.session_state.user = None
    if "profile" not in st.session_state:
        st.session_state.profile = None
    if "sb_client" not in st.session_state:
        st.session_state.sb_client = get_supabase()


def login(email: str, password: str) -> tuple[bool, str]:
    sb = get_supabase()
    if not sb:
        return False, "Supabase no está configurado. Revisa SUPABASE_URL y SUPABASE_KEY."
    try:
        res = sb.auth.sign_in_with_password({"email": email, "password": password})
        if res.user is None:
            return False, "Credenciales incorrectas."
        st.session_state.user = res.user
        st.session_state.sb_client = sb
        # Cargar perfil
        profile = fetch_profile(res.user.id)
        st.session_state.profile = profile
        return True, "OK"
    except Exception as e:
        msg = str(e)
        if "Invalid login credentials" in msg:
            return False, "Email o contraseña incorrectos."
        return False, f"Error de login: {msg}"


def logout():
    sb = st.session_state.get("sb_client") or get_supabase()
    if sb:
        try:
            sb.auth.sign_out()
        except Exception:
            pass
    st.session_state.user = None
    st.session_state.profile = None


def change_password(new_password: str) -> tuple[bool, str]:
    sb = st.session_state.get("sb_client")
    if not sb or not st.session_state.user:
        return False, "No hay sesión activa."
    try:
        sb.auth.update_user({"password": new_password})
        return True, "Contraseña actualizada."
    except Exception as e:
        return False, f"Error: {e}"


def fetch_profile(user_id: str) -> Optional[Dict]:
    sb = get_supabase()
    if not sb:
        return None
    try:
        res = sb.table("profiles").select("*").eq("id", user_id).single().execute()
        return res.data
    except Exception:
        return None


def current_role() -> str:
    p = st.session_state.get("profile") or {}
    return p.get("role", "profesor")


def can_edit() -> bool:
    return current_role() != "profesor"


def allowed_years() -> List[int]:
    return ROLE_YEARS.get(current_role(), [1, 2, 3, 4])


def is_admin() -> bool:
    return current_role() in ("vicedecano", "decana")


# ---------------------------------------------------------------------------
# Admin: crear usuarios
# ---------------------------------------------------------------------------
def create_user(email: str, password: str, full_name: str, role: str) -> tuple[bool, str]:
    if role not in VALID_ROLES:
        return False, f"Rol inválido: {role}"
    admin = get_admin_client()
    if not admin:
        return False, "Falta SUPABASE_SERVICE_KEY para crear usuarios."
    try:
        # Crear en Auth
        res = admin.auth.admin.create_user({
            "email": email,
            "password": password,
            "email_confirm": True,  # no necesita confirmar correo
        })
        user_id = res.user.id
        # Crear perfil
        admin.table("profiles").upsert({
            "id": user_id,
            "email": email,
            "full_name": full_name,
            "role": role,
        }).execute()
        return True, f"Usuario {email} creado con rol {ROLE_LABELS.get(role, role)}."
    except Exception as e:
        return False, f"Error creando usuario: {e}"


def list_users() -> List[Dict]:
    admin = get_admin_client()
    if not admin:
        return []
    try:
        res = admin.table("profiles").select("*").order("full_name").execute()
        return res.data or []
    except Exception:
        return []


def update_user_role(user_id: str, role: str) -> tuple[bool, str]:
    if role not in VALID_ROLES:
        return False, "Rol inválido"
    admin = get_admin_client()
    if not admin:
        return False, "Falta SUPABASE_SERVICE_KEY"
    try:
        admin.table("profiles").update({"role": role}).eq("id", user_id).execute()
        return True, "Rol actualizado"
    except Exception as e:
        return False, str(e)
