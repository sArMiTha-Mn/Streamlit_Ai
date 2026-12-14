"""Tiny client for the Nova FastAPI backend. Streamlit has NO AI logic of its own:
every call goes to the same backend (and database) that the React app uses."""
import os
import requests
import streamlit as st

BASE = os.getenv("NOVA_API_URL", "http://localhost:8000")


class ApiError(Exception):
    pass


def _headers():
    t = st.session_state.get("token")
    return {"Authorization": f"Bearer {t}"} if t else {}


def call(method: str, path: str, **kw):
    try:
        r = requests.request(method, BASE + path, headers=_headers(), timeout=180, **kw)
    except requests.RequestException:
        raise ApiError(f"Cannot reach the Nova backend at {BASE}. Start it first (see README).")
    if r.status_code == 401 and st.session_state.get("token"):
        st.session_state.pop("token", None)
        st.session_state.pop("user", None)
        raise ApiError("Your session ended. Please sign in again.")
    if not r.ok:
        try:
            d = r.json().get("detail")
            d = "; ".join(x.get("msg", str(x)) for x in d) if isinstance(d, list) else d
        except ValueError:
            d = None
        raise ApiError(d or f"Request failed ({r.status_code}).")
    return r.json()


def get(path, **kw): return call("GET", path, **kw)
def post(path, body=None, **kw): return call("POST", path, json=body, **kw)
