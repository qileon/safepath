"""SafePath Premium payments through Polar (https://polar.sh), a merchant of record.

The card is entered on Polar's own checkout page and never reaches this app. The app does two things:
creates a checkout session, and after the customer comes back asks Polar whether that session was paid.

Settings are read from environment variables or from .streamlit/secrets.toml (never committed):
  POLAR_ACCESS_TOKEN  organization access token with the checkouts:write scope
  POLAR_PRODUCT_ID    id of the Premium subscription product
  POLAR_SERVER        "sandbox" (default, test cards only) or "production"
  APP_URL             optional public address of the app, used for return and share links
"""
import json
import os
import urllib.parse
import urllib.request
import uuid

import streamlit as st

SERVERS = {"sandbox": "https://sandbox-api.polar.sh", "production": "https://api.polar.sh"}


def setting(name, default=""):
    value = os.environ.get(name)
    if not value:
        try:
            value = st.secrets.get(name, default)
        except Exception:  # no secrets file at all
            value = default
    return str(value).strip()


def configured():
    return bool(setting("POLAR_ACCESS_TOKEN") and setting("POLAR_PRODUCT_ID"))


def is_sandbox():
    return setting("POLAR_SERVER", "sandbox") != "production"


def _call(path, body=None):
    base = setting("POLAR_API_BASE") or SERVERS["sandbox" if is_sandbox() else "production"]
    req = urllib.request.Request(
        base + path, data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + setting("POLAR_ACCESS_TOKEN"), "Polar-Version": "2026-10",
                 "Content-Type": "application/json", "User-Agent": "SafePath/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def app_url():
    url = setting("APP_URL") or (st.context.url or "http://localhost:8501")
    p = urllib.parse.urlsplit(url)
    path = p.path.split("/~/")[0].rstrip("/")  # Streamlit Cloud serves the app from /~/+/
    return f"{p.scheme}://{p.netloc}{path}/"


def create_checkout(route_query=""):
    """Returns the address of a new Polar checkout page. Raises if Polar cannot be reached."""
    success = app_url() + "?checkout_id={CHECKOUT_ID}" + ("&" + route_query if route_query else "")
    out = _call("/v1/checkouts/", {"products": [setting("POLAR_PRODUCT_ID")], "currency": "usd", "success_url": success})
    return out["url"]


def checkout_status(checkout_id):
    """'paid', 'processing' or 'unpaid', as reported by Polar (never taken from the return link itself)."""
    try:
        cid = str(uuid.UUID(str(checkout_id)))
        out = _call("/v1/checkouts/" + cid)
    except Exception:
        return "unpaid"
    if out.get("product_id") != setting("POLAR_PRODUCT_ID"):
        return "unpaid"
    return {"succeeded": "paid", "confirmed": "processing"}.get(out.get("status"), "unpaid")
