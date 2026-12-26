"""The database can't be reached: the schedule and the chat run on the built-in demo data, clearly marked, and go back
to live data by themselves. The Staff page and shared conversations never use demo data."""

import sqlite3

import pytest
import streamlit as st
from sqlalchemy import create_engine, func, select
from streamlit.testing.v1 import AppTest

from concierge import agent, chats, config, db, seed, staff, tools, ui
from tests.conftest import TODAY
from tests.test_pages import fake_respond

APP = str(config.ROOT / "app.py")


class Switch:
    """A database that can be switched off and on. `tries` counts connection attempts while it is off."""

    def __init__(self, path):
        self.path, self.down, self.tries = path, True, 0

    def connect(self):
        if self.down:
            self.tries += 1
            raise sqlite3.OperationalError("connection refused: test-only-reason")
        return sqlite3.connect(self.path, check_same_thread=False)


@pytest.fixture
def live(engine, monkeypatch):
    """The live database is down; `live.down = False` brings it back. Demo data keeps its own engine."""
    st.cache_resource.clear()
    switch = Switch(engine.url.database)
    from sqlalchemy.pool import NullPool

    live_engine = create_engine("sqlite://", creator=switch.connect, poolclass=NullPool)
    real = db.make_engine
    monkeypatch.setattr(db, "make_engine", lambda url=None: real(url) if url else live_engine)
    monkeypatch.setattr(db.connect, "__defaults__", (4, lambda seconds: None))
    monkeypatch.setattr(agent, "respond", fake_respond)
    yield switch
    st.cache_resource.clear()


def visit(page=None, **query):
    at = AppTest.from_file(APP, default_timeout=60)
    for k, v in query.items():
        at.query_params[k] = v
    at.run()
    return at.switch_page(page).run() if page else at


def a_minute_later():
    ui._outage()["until"] = 0.001  # the past, and still "known to be down"


def count(engine, table) -> int:
    with engine.connect() as conn:
        return conn.execute(select(func.count()).select_from(table)).scalar_one()


@pytest.mark.parametrize("page", [None, "views/concierge.py"])
def test_guest_pages_show_demo_data_with_a_banner(live, capsys, page):
    at = visit(page)
    assert not at.exception
    assert [w.value for w in at.warning] == [ui.DEMO_BANNER]
    assert "test-only-reason" in capsys.readouterr().out  # the owner can still read the cause in the log
    about = at.switch_page("views/about.py").run()
    assert not about.exception and not about.warning


def test_the_demo_schedule_is_the_synthetic_seed_and_filters_work(live):
    at = visit(property="mountain-lodge")
    assert any("Guided morning trek" in m.value for m in at.markdown)
    assert "What's on at" not in at.title[0].value  # the keep-awake check must still see an outage
    at.toggle[0].set_value(True).run()
    assert not any("Yoga in the loft" in m.value for m in at.markdown)
    with ui._demo()[1].connect() as conn:
        rows = [dict(r._mapping) for r in conn.execute(select(db.activities).where(db.activities.c.date == str(TODAY)))]
    assert sorted(rows, key=lambda r: r["id"]) == sorted(seed.activity_rows(TODAY), key=lambda r: r["id"])


def test_one_slow_try_then_demo_data_at_once(live):
    visit()
    assert live.tries == 4  # the cold-start retries, once
    visit()
    visit("views/concierge.py")
    assert live.tries == 4  # nobody else waits
    a_minute_later()
    visit()
    assert live.tries == 5  # one quick check


def test_chat_works_on_demo_data_and_nothing_reaches_the_live_database(live, engine):
    at = visit("views/concierge.py")
    at.chat_input[0].set_value("What can we do tomorrow morning?").run()
    assert not at.exception
    assert any("Kids club at 09:30" in m.value for m in at.markdown)
    assert not any(b.label == "Share this conversation" for b in at.button)  # the link would break later
    assert any("not kept" in c.value for c in at.sidebar.caption)
    assert count(ui._demo()[1], db.messages) == 2 and count(ui._demo()[1], db.usage_daily) == 1  # caps still count
    assert count(engine, db.messages) == 0


def test_booking_requests_are_refused_on_demo_data(live, engine, monkeypatch):
    seen = {}

    def tries_to_book(message, ctx, history=None, client=None, on_step=None, turn=None, room=""):
        seen["prompt"] = agent.system_prompt(ctx)
        ctx.last_user_message = "yes please"
        args = {"activity_id": "BR-20261103-kids", "party_size": 2, "guest_confirmed": True}
        seen["result"] = tools.call(ctx, "create_booking_request", args)
        turn.answer = "Please ask the activities desk."
        yield turn.answer

    monkeypatch.setattr(agent, "respond", tries_to_book)
    at = visit("views/concierge.py")
    at.chat_input[0].set_value("Yes, please book it").run()
    assert "switched off" in str(seen["result"]) and "request_id" not in str(seen["result"])
    assert agent.DEMO_NOTE in seen["prompt"]
    assert not staff.requests(engine) and not staff.requests(ui._demo()[1])


def test_the_normal_prompt_has_no_demo_note(tctx):
    assert agent.DEMO_NOTE not in agent.system_prompt(tctx())


def test_back_to_live_data_by_itself(live, engine):
    at = visit("views/concierge.py")
    at.chat_input[0].set_value("What can we do tomorrow morning?").run()
    demo_chat = at.session_state["conversation"]
    live.down = False
    a_minute_later()
    at.run()
    assert not at.exception and not at.warning
    assert "conversation" not in at.session_state  # the demo chat doesn't exist in the live database
    at.chat_input[0].set_value("And tomorrow?").run()
    assert not at.exception
    (conv,) = chats.list_for(engine, at.session_state["visitor"])
    assert conv["id"] != demo_chat
    schedule = visit()
    assert "What's on at" in schedule.title[0].value and not schedule.warning


def test_a_live_chat_survives_an_outage(live, engine):
    live.down = False
    at = visit("views/concierge.py")
    at.chat_input[0].set_value("What can we do tomorrow morning?").run()
    saved = at.session_state["conversation"]
    live.down = True
    at.run()
    at.chat_input[0].set_value("Hello again").run()  # a new demo conversation, not a write to a missing one
    assert not at.exception and [w.value for w in at.warning] == [ui.DEMO_BANNER]
    assert at.session_state["conversation"] != saved
    live.down = False
    a_minute_later()
    at.run()
    assert any(b.key == f"c-{saved}" for b in at.sidebar.button)  # listed again
    assert len(chats.load(engine, saved)[1]) == 2


def test_database_lost_in_the_middle_of_a_page(live, monkeypatch):
    """The first connection works, then the page's own query fails: the page runs again on demo data."""
    monkeypatch.setattr(ui, "_live", lambda attempts=4: ui._engine())
    at = visit()
    assert not at.exception and [w.value for w in at.warning] == [ui.DEMO_BANNER]
    assert any("Kids club" in m.value for m in at.markdown)


def test_no_endless_loop_when_the_demo_data_fails_too(live, monkeypatch):
    monkeypatch.setattr(ui, "_demo", lambda: (None, ui._engine()))
    monkeypatch.setattr(ui, "_demo_ready", lambda day: True)
    at = visit()
    assert not at.exception and at.warning[-1].value == ui.DATABASE_DOWN


def test_staff_and_shared_links_never_use_demo_data(live, monkeypatch):
    monkeypatch.setattr(config, "staff_password", lambda: "test-only-password")
    for at in (visit("views/staff.py"), visit(share="any-token")):
        assert not at.exception and at.warning[-1].value == ui.DATABASE_DOWN
        assert not at.text_input
