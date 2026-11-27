"""
Configuración centralizada. Lee primero st.secrets (Streamlit Cloud) y luego variables de entorno / .env.

Regla de backend: si hay SUPABASE_URL + alguna clave y USE_LOCAL_DB no es "true", se usa Supabase.
(Antes, si USE_LOCAL_DB faltaba en los Secrets, la app caía en silencio a SQLite, que en Streamlit
Cloud se borra con cada reinicio.)
"""
import os

from dotenv import load_dotenv

load_dotenv()
try:
    import streamlit as st
except ImportError:  # pruebas sin streamlit
    st = None


def secret(name: str, default: str = "") -> str:
    if st is not None:
        try:
            if name in st.secrets:
                return str(st.secrets[name])
        except Exception:
            pass
    return os.getenv(name, default)


SUPABASE_URL = secret("SUPABASE_URL")
SUPABASE_ANON_KEY = secret("SUPABASE_KEY")
SUPABASE_SERVICE_KEY = secret("SUPABASE_SERVICE_KEY")
FORCE_LOCAL = secret("USE_LOCAL_DB").lower() == "true"


def use_supabase() -> bool:
    return (not FORCE_LOCAL) and bool(SUPABASE_URL and (SUPABASE_SERVICE_KEY or SUPABASE_ANON_KEY))


def backend_name() -> str:
    return "supabase" if use_supabase() else "sqlite"
