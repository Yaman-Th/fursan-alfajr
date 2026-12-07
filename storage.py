import json
import os
from datetime import datetime

import streamlit as st

from config import DB_SHEET_ID, DB_TAB_PREFIX, TEMP_DATA_DIR
from sheets_client import get_service

COLLECTIONS = ("locations", "groups", "students", "teachers", "attendance", "settings")
CHUNK_SIZE = 40000

CACHE_DIR = os.path.join(TEMP_DATA_DIR, "db")
os.makedirs(CACHE_DIR, exist_ok=True)

_MEMORY = {name: None for name in COLLECTIONS}


def _db_sheet_id():
    # secret override
    try:
        val = st.secrets.get("DB_SHEET_ID")
        if val:
            return str(val)
    except Exception:
        pass
    if DB_SHEET_ID:
        return DB_SHEET_ID
    return ""


def _tab(name):
    return f"{DB_TAB_PREFIX}{name}"


def _cache_path(name):
    return os.path.join(CACHE_DIR, f"{name}.json")


def _load_local(name):
    path = _cache_path(name)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def _save_local(name, rows):
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(_cache_path(name), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)


def _ensure_tabs(service, sheet_id):
    meta = service.spreadsheets().get(
        spreadsheetId=sheet_id,
        fields="sheets(properties(title))",
    ).execute()
    existing = {s["properties"]["title"] for s in meta.get("sheets", [])}
    missing = [_tab(n) for n in COLLECTIONS if _tab(n) not in existing]
    if missing:
        requests = [{"addSheet": {"properties": {"title": t}}} for t in missing]
        service.spreadsheets().batchUpdate(
            spreadsheetId=sheet_id, body={"requests": requests}
        ).execute()


def _load_remote(name):
    sheet_id = _db_sheet_id()
    if not sheet_id:
        return None
    service = get_service()
    _ensure_tabs(service, sheet_id)
    result = service.spreadsheets().values().get(
        spreadsheetId=sheet_id,
        range=f"{_tab(name)}!A1:A",
        valueRenderOption="FORMATTED_VALUE",
    ).execute()
    vals = [r[0] for r in result.get("values", []) if r]
    if not vals:
        return []
    return json.loads("".join(vals))


def _save_remote(name, rows):
    sheet_id = _db_sheet_id()
    if not sheet_id:
        return False
    service = get_service()
    _ensure_tabs(service, sheet_id)
    text = json.dumps(rows, ensure_ascii=False)
    chunks = [text[i:i + CHUNK_SIZE] for i in range(0, len(text), CHUNK_SIZE)]
    values = [[c] for c in chunks] if chunks else [[""]]
    tab = _tab(name)
    service.spreadsheets().values().clear(
        spreadsheetId=sheet_id, range=f"{tab}!A:A"
    ).execute()
    service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range=f"{tab}!A1",
        valueInputOption="RAW",
        body={"values": values},
    ).execute()
    return True


def load_collection(name):
    if name not in COLLECTIONS:
        raise ValueError(f"Unknown collection: {name}")
    if _MEMORY.get(name) is not None:
        return _MEMORY[name]
    rows = None
    try:
        rows = _load_remote(name)
    except Exception as e:
        # keep local fallback; surface error once
        st.session_state.setdefault("storage_error", str(e))
        rows = None
    if rows is None:
        rows = _load_local(name)
    if not isinstance(rows, list):
        rows = []
    _MEMORY[name] = rows
    # refresh local cache when remote loaded
    try:
        if _db_sheet_id() and rows is not None:
            _save_local(name, rows)
    except Exception:
        pass
    return rows


def save_collection(name, rows):
    if name not in COLLECTIONS:
        raise ValueError(f"Unknown collection: {name}")
    _MEMORY[name] = rows
    _save_local(name, rows)
    try:
        ok = _save_remote(name, rows)
        if ok:
            st.session_state.pop("storage_error", None)
        return ok
    except Exception as e:
        st.session_state["storage_error"] = str(e)
        return False


def reload_all():
    for name in COLLECTIONS:
        _MEMORY[name] = None
    # force reload
    data = {}
    for name in COLLECTIONS:
        data[name] = load_collection(name)
    return data


def get_status():
    return {
        "sheet_id": _db_sheet_id(),
        "mode": "google_sheets" if _db_sheet_id() else "local_only",
        "cache_dir": CACHE_DIR,
        "error": st.session_state.get("storage_error"),
    }
