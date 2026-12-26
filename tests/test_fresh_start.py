"""The first visit after a server start may go straight to a page address (a bookmarked chat: /concierge?v=...).

Each case runs in a new Python process, because the bug this guards against only shows up there: with a folder named
`pages/`, Streamlit builds its own page menu and runs the page file without app.py until app.py has run once. The other
tests can't see it: pytest already put src/ on the import path.
"""

import json
import os
import subprocess
import sys

import pytest

from concierge import config

FIRST_VISIT = """
import json, sys
from streamlit.testing.v1 import AppTest

app, page, query = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
at = AppTest.from_file(app, default_timeout=60)
for name, value in query.items():
    at.query_params[name] = value
at.switch_page(page).run()
print(json.dumps({
    "errors": [e.message for e in at.exception],
    "title": [t.value for t in at.title],
    "sidebar": [s.label for s in at.sidebar.selectbox],
    "visitor": at.session_state["visitor"] if "visitor" in at.session_state else None,
}))
"""


def first_visit(page: str, tmp_path, **query) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env |= {"SQLITE_PATH": str(tmp_path / "fresh.db"), "PYTHONIOENCODING": "utf-8"}
    done = subprocess.run(
        [sys.executable, "-c", FIRST_VISIT, str(config.ROOT / "app.py"), page, json.dumps(query)],
        cwd=config.ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("query", [{}, {"v": "saved-visitor"}])
def test_the_chat_page_can_be_the_first_page_opened(tmp_path, query):
    seen = first_visit("views/concierge.py", tmp_path, **query)
    assert seen["errors"] == []
    assert "Concierge" in seen["title"][0]
    assert seen["sidebar"] == ["You're staying at"]  # app.py ran, so this is the app's own menu and sidebar
    if query:
        assert seen["visitor"] == "saved-visitor"  # the bookmarked address still finds its conversations


def test_streamlit_finds_no_pages_folder():
    """A folder with this name brings back Streamlit's automatic page menu and the bug above."""
    assert not (config.ROOT / "pages").exists()
