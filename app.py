"""Resort Activities Concierge: today's schedule, a concierge chat that can request bookings, and a staff side.

streamlit run app.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import streamlit as st
from hotelplatform import bots, jsonlog

from concierge import chats, config, ops, ui

st.set_page_config(page_title="Resort Activities Concierge", page_icon="🌴", layout="wide")

if bots.is_bot(st.query_params):  # streamlit-keep-awake: nothing asked, nothing logged, the database stays asleep
    st.caption("Awake.")
    st.stop()


@st.cache_resource(show_spinner=False)
def startup_log() -> bool:
    """Once per server start: the JSON lines every hotel app writes (version, settings set/missing, dependencies)."""
    ops.configure_logs()
    jsonlog.app_start(app_version=ops.APP_VERSION)
    jsonlog.config_loaded(["ANTHROPIC_API_KEY", "DATABASE_URL", "ADMIN_PASSWORD", "STAFF_PASSWORD"],
                          model=config.LLM_MODEL)  # fmt: skip
    jsonlog.dependency_health(ops.dependencies())
    return True


startup_log()


def shared_view(token: str):
    st.title("🌴 Concierge · shared conversation")
    st.caption("Read-only. Personal details were removed before this was saved. Synthetic data.")
    conv, msgs = chats.by_token(ui.engine(), token)
    if conv is None:
        st.warning(
            "This link is damaged or the conversation no longer exists.",
            icon=":material/link_off:",
        )
    for m in msgs:
        role = {"user": "user", "assistant": "assistant"}.get(m["role"], "assistant")
        with st.chat_message(role, avatar=":material/campaign:" if m["role"] == "notice" else None):
            st.text(m["content"])
            if m["meta"].get("sources"):
                st.caption("Sources: " + " · ".join(dict.fromkeys(m["meta"]["sources"])))
    st.link_button("Open the concierge", "/", icon=":material/chat:")


token = st.query_params.get("share")
if token:
    with ui.friendly_database_errors():
        shared_view(token)
    st.stop()

# The page files live in views/, not pages/: Streamlit runs files in a folder named pages/ without this script when one
# of them is the first page opened after a server start. The addresses (/concierge, /about, /staff) come from below.
pages = [
    st.Page(
        "views/schedule.py",
        title="Today & Tomorrow",
        icon=":material/event:",
        default=True,
    ),
    st.Page("views/concierge.py", title="Concierge chat", icon=":material/chat:"),
    st.Page("views/about.py", title="About this project", icon=":material/info:"),
]
# The Staff page is this app's Admin page: absent without ADMIN_PASSWORD (or STAFF_PASSWORD), out of the menu until
# staff sign in at /staff.
if config.staff_password():
    gate = st.session_state.get("staff_gate")
    pages.append(
        st.Page(
            "views/staff.py",
            title="Staff",
            icon=":material/badge:",
            url_path="staff",
            visibility="visible" if gate and gate.unlocked else "hidden",
        )
    )
GUEST_PAGES = ("", "concierge")  # the schedule and the chat can run on demo data; the Staff page never does
nav = st.navigation(pages)
ui.sidebar()
with ui.friendly_database_errors(demo_fallback=nav.url_path in GUEST_PAGES):
    nav.run()
