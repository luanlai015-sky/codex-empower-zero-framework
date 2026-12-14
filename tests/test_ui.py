from pathlib import Path

from streamlit.testing.v1 import AppTest


APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_ui_starts_and_demo_stays_unapproved(monkeypatch):
    monkeypatch.delenv("CODEX_EMPOWER_ALLOW_CUSTOM_ENDPOINT", raising=False)
    at = AppTest.from_file(APP, default_timeout=20).run()
    assert not at.exception
    for language in ("简体中文", "繁體中文", "日本語", "English"):
        at.selectbox[0].set_value(language).run()
        assert not at.exception
    at.button(key="load_demo").click().run()
    assert not at.exception
    assert at.session_state["current_pkg"]["blueprint"]["agent_name"] == "Ticket Triage Demo"
    state = at.session_state["gate_state"]
    assert state["report"] is None and state["review"] is None and state["approval"] is None
    assert at.button(key="run_contract").disabled
    assert any("HOLD" in warning.value for warning in at.warning)
