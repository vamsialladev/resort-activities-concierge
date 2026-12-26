"""What every page shares: the database (with a friendly message when it can't be reached), the visitor, property and
room from the address, and the sidebar links."""

from contextlib import contextmanager

import streamlit as st
from hotelplatform import jsonlog
from sqlalchemy.exc import OperationalError

from concierge import chats, config, db, retrieval, seed

ICONS = {"beach-resort": "🏖️", "mountain-lodge": "🏔️"}
DATABASE_DOWN = (
    "This page can't load right now because the database isn't answering. Please try again in a few minutes. "
    "**About this project** works without it."
)


@st.cache_resource(show_spinner=False)
def _engine():
    return db.make_engine()


@st.cache_resource(show_spinner=False)
def _ready(day: str) -> bool:
    """Tables exist and the 14-day schedule from `day` is filled. Runs once per day per app process."""
    seed.ensure_window(_engine(), config.today())
    retrieval.warm_up()
    return True


@contextmanager
def friendly_database_errors():
    """A short message instead of a stack trace when the database can't be reached. The real reason (quota, wrong
    password, network) goes to the app's log, with secrets masked."""
    try:
        yield
    except (db.WakingUp, OperationalError) as exc:
        jsonlog.exception(exc.__cause__ if isinstance(exc, db.WakingUp) else exc, where="database")
        st.warning(DATABASE_DOWN, icon=":material/cloud_off:")
        st.stop()


def engine():
    """The engine, after the schedule is ready. Neon's free tier sleeps; waking it takes a few seconds, so the first
    connection is the one that retries. If it still fails, the page stops here with a friendly message."""
    with friendly_database_errors():
        with st.spinner("Waking up the database (the free tier sleeps when nobody's around)..."):
            db.connect(_engine()).close()
            _ready(config.today().isoformat())
    return _engine()


def context() -> dict:
    """Visitor, property and room: from the address the first time (a room QR code sets property and room), then
    from the session. The visitor ID is random and anonymous."""
    s = st.session_state
    qp = st.query_params
    if "visitor" not in s:
        s.visitor = qp.get("v") or chats.new_visitor_id()
    if "property" not in s:
        s.property = qp.get("property") if qp.get("property") in config.PROPERTIES else "beach-resort"
    if "room" not in s:
        room = (qp.get("room") or "")[:8]
        s.room = room if room.isalnum() else ""
    return {"visitor": s.visitor, "property": s.property, "room": s.room}


def sidebar():
    ctx = context()
    with st.sidebar:
        options = list(config.PROPERTIES)
        prop = st.selectbox(
            "You're staying at",
            options,
            index=options.index(ctx["property"]),
            format_func=lambda p: f"{ICONS[p]} {config.PROPERTIES[p]}",
        )
        if prop != ctx["property"]:
            st.session_state.property = prop
            st.session_state.pop("conversation", None)
            st.rerun()
        if ctx["room"]:
            st.caption(f"Room {ctx['room']} (from your room's QR code)")
        st.divider()
        if config.DEMO_VIDEO_URL:
            st.link_button(
                "Watch the 90-second demo",
                config.DEMO_VIDEO_URL,
                icon=":material/play_circle:",
            )
        st.link_button("GitHub", config.REPO_URL, icon=":material/code:")
        st.link_button("Portfolio", config.PORTFOLIO_URL, icon=":material/person:")
        st.caption("Stage 6 of a simulated client engagement. Synthetic data: no real guests, rooms or prices.")
        st.caption(
            "Privacy: questions, answers and each step's trace are logged to improve the service, with personal "
            "details removed first, and deleted after 30 days."
        )


def base_url() -> str:
    return config.APP_URL or (st.context.url or "").split("?", 1)[0]
