"""
services/auth.py

Lightweight password gate for the Streamlit app.

Not a replacement for real identity-aware auth (Cloudflare Access,
oauth2-proxy, etc.) — this is a stopgap so the app isn't wide open the
moment it's deployed somewhere reachable. Swap this out first if you
get real users.

Usage (top of ui/streamlit_ui.py render()):

    from services.auth import require_login

    def render() -> None:
        st.set_page_config(...)
        if not require_login():
            return
        ...
"""

from __future__ import annotations

import hmac
import os
import time

import streamlit as st

# How long a successful login is remembered in the browser session.
SESSION_TTL_SECONDS = 8 * 60 * 60  # 8 hours


def _app_password() -> str:
    """
    Reads APP_PASSWORD from the environment. Empty means auth is
    disabled (e.g. local dev) — but this is logged loudly so it's
    never silently skipped in a deployed environment.
    """

    return os.getenv("APP_PASSWORD", "")


def _check_password(candidate: str, expected: str) -> bool:
    """Constant-time comparison to avoid timing attacks on the password."""

    return hmac.compare_digest(candidate.encode(), expected.encode())


def require_login() -> bool:
    """
    Renders a login form if the user isn't authenticated yet.

    Returns True if the caller should proceed to render the rest of
    the app, False if it should stop (the login form was shown
    instead).
    """

    expected = _app_password()

    if not expected:
        # No password configured. Fine for local dev; you should see
        # this warning as a signal to set APP_PASSWORD before deploying.
        st.warning(
            "⚠️ APP_PASSWORD is not set — this app is running with no "
            "authentication. Set APP_PASSWORD before deploying.",
            icon="⚠️",
        )
        return True

    authed_at = st.session_state.get("_authed_at")

    if authed_at and (time.time() - authed_at) < SESSION_TTL_SECONDS:
        return True

    st.title("🔒 Sign in")
    st.caption("This app requires a password to run research jobs.")

    with st.form("login_form"):
        pw = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")

    if submitted:
        if _check_password(pw, expected):
            st.session_state["_authed_at"] = time.time()
            st.rerun()
        else:
            st.error("Incorrect password.")

    return False