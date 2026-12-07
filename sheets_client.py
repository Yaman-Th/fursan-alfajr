import os
import json
import math

from google.oauth2 import service_account
from googleapiclient.discovery import build

from config import GOOGLE_SHEETS_CREDENTIALS_FILE

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def _parse_creds_json(raw):
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # fix private_key newlines if stored as raw newlines
    import re
    m = re.search(r'"private_key":\s*"(.+?)"', raw, re.DOTALL)
    if m:
        raw_key = m.group(1)
        fixed_key = raw_key.replace("\n", "\\n").replace("\r", "")
        raw_fixed = raw[: m.start(1)] + fixed_key + raw[m.end(1) :]
        return json.loads(raw_fixed)
    raise


def _secret_value(st, *paths):
    for path in paths:
        node = st.secrets
        try:
            for k in path:
                node = node[k]
            if node:
                return node
        except Exception:
            continue
    return None


def get_credentials():
    try:
        import streamlit as st
        from collections.abc import Mapping

        creds_json = _secret_value(
            st,
            ("GOOGLE_SHEETS_CREDENTIALS",),
            ("gcp_service_account",),  # also allow dict-style secret
        )
        if creds_json and not isinstance(creds_json, str):
            # st.secrets may return an AttrDict / Secrets mapping for TOML sections
            try:
                return service_account.Credentials.from_service_account_info(dict(creds_json), scopes=SCOPES)
            except TypeError:
                pass
        if isinstance(creds_json, Mapping):
            return service_account.Credentials.from_service_account_info(dict(creds_json), scopes=SCOPES)
        if creds_json:
            info = _parse_creds_json(creds_json)
            return service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
        # dict-style gcp_service_account may be accessible as mapping
        try:
            gcp = st.secrets["gcp_service_account"]
            if gcp:
                return service_account.Credentials.from_service_account_info(dict(gcp), scopes=SCOPES)
        except Exception:
            pass
    except Exception:
        pass

    if os.path.exists(GOOGLE_SHEETS_CREDENTIALS_FILE):
        return service_account.Credentials.from_service_account_file(
            GOOGLE_SHEETS_CREDENTIALS_FILE, scopes=SCOPES
        )

    raise FileNotFoundError(
        "لم يتم العثور على بيانات اعتماد Google. "
        "ضع ملف service_account.json محلياً أو أضف GOOGLE_SHEETS_CREDENTIALS في secrets."
    )


def get_service():
    return build("sheets", "v4", credentials=get_credentials())


def clean_value(v):
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return ""
    return v if v is not None else ""
