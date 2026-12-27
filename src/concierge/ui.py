"""What every page shares: the database (with demo data or a friendly message when it can't be reached), the visitor,
property and room from the address, and the sidebar links."""

import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import streamlit as st
from hotelplatform import jsonlog
from sqlalchemy.exc import OperationalError

from concierge import chats, config, db, retrieval, seed

ICONS = {"beach-resort": "🏖️", "mountain-lodge": "🏔️"}
DATABASE_DOWN = (
    "This page can't load right now because the database isn't answering. Please try again in a few minutes. "
    "**Today & Tomorrow** and **Concierge chat** (with demo data) and **About this project** work without it."
)
DEMO_BANNER = (
    "**Demo data.** The live database isn't answering, so this is the app's built-in sample schedule. You can look "
    "around and chat, but booking requests are switched off and this chat won't be kept."
)
RETRY_LIVE_S = 60  # while the database is down, one visit a minute checks it; the others get demo data at once


@st.cache_resource(show_spinner=False)
def _engine():
    return db.make_engine()


@st.cache_resource(show_spinner=False)
def _ready(day: str) -> bool:
    """Tables exist and the 14-day schedule from `day` is filled. Runs once per day per app process."""
    seed.ensure_window(_engine(), config.today())
    retrieval.warm_up()
    return True


@st.cache_resource(show_spinner=False)
def _outage() -> dict:
    """Shared by every visitor of this process: until when (monotonic seconds) to use demo data without checking the
    database. 0 = the database is fine."""
    return {"until": 0.0}


@st.cache_resource(show_spinner=False)
def _demo():
    """A temporary SQLite file for the demo data. It goes away with the process; nothing in it reaches Postgres."""
    folder = tempfile.TemporaryDirectory(prefix="concierge-demo-", ignore_cleanup_errors=True)
    return folder, db.make_engine(f"sqlite:///{(Path(folder.name) / 'demo.db').as_posix()}")


@st.cache_resource(show_spinner=False)
def _demo_ready(day: str) -> bool:
    """The same synthetic schedule and stays as scripts/seed.py, built from the code: no network needed."""
    seed.ensure_window(_demo()[1], config.today())
    retrieval.warm_up()
    return True


def _log_outage(exc: Exception) -> None:
    """The real reason (quota, wrong password, network) goes to the app's log, with secrets masked."""
    jsonlog.exception(exc.__cause__ if isinstance(exc, db.WakingUp) else exc, where="database")


@contextmanager
def friendly_database_errors(demo_fallback: bool = False):
    """A short message instead of a stack trace when the database can't be reached. With demo_fallback, the page runs
    again on demo data instead (once: if the demo data fails too, the message shows)."""
    try:
        yield
    except (db.WakingUp, OperationalError) as exc:
        _log_outage(exc)
        if demo_fallback and st.session_state.get("data_source") != "demo":
            _outage()["until"] = time.monotonic() + RETRY_LIVE_S
            st.rerun()
        st.warning(DATABASE_DOWN, icon=":material/cloud_off:")
        st.stop()


def _live(attempts: int = 4):
    """The live engine, after the schedule is ready. Neon's free tier sleeps; waking it takes a few seconds, so the
    first connection is the one that retries."""
    with st.spinner("Waking up the database (the free tier sleeps when nobody's around)..."):
        db.connect(_engine(), attempts).close()
        _ready(config.today().isoformat())
    _outage()["until"] = 0.0
    return _engine()


def engine():
    """The live database or nothing: for the Staff page and shared conversations, where demo data would be wrong. If it
    can't be reached, the page stops here with a friendly message."""
    with friendly_database_errors():
        return _live()


def guest_engine():
    """(engine, demo) for the schedule and the chat: the live database, or the built-in demo data with a banner when it
    can't be reached. The first failure uses all retries; after that, one quick check a minute, so nobody waits on
    every click and the app goes back to live data by itself."""
    outage = _outage()
    if time.monotonic() >= outage["until"]:
        known = outage["until"] > 0
        if known:
            outage["until"] = time.monotonic() + RETRY_LIVE_S  # other visitors don't wait for this check
        try:
            live = _live(attempts=1 if known else 4)
            _use("live")
            return live, False
        except (db.WakingUp, OperationalError) as exc:
            _log_outage(exc)
            outage["until"] = time.monotonic() + RETRY_LIVE_S
    _demo_ready(config.today().isoformat())
    _use("demo")
    st.warning(DEMO_BANNER, icon=":material/cloud_off:")
    return _demo()[1], True


def _use(source: str) -> None:
    """A conversation exists only in the database it started in, so changing between live and demo starts a new one.
    Saved live conversations are listed again as soon as the database is back."""
    s = st.session_state
    if s.get("data_source", source) != source:
        s.pop("conversation", None)
        s.pop("share", None)
    s.data_source = source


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
