from pathlib import Path

from streamlit.testing.v1 import AppTest
from tests.fixtures import REQUEST


APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


def start(service):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["service"] = service
    return at.run()


def button(at, label):
    return next(b for b in at.button if b.label == label)


def test_three_tabs(service):
    at = start(service)
    assert not at.exception
    assert [t.label for t in at.tabs] == ["База знань", "Команда агентів", "Історія і метрики"]


def test_chat_sources_and_history(service):
    at = start(service)
    at.chat_input[0].set_value("Які вимоги до Dockerfile для React?").run()
    assert not at.exception
    assert any("obsidian://open?vault=demo-vault" in m.value for m in at.markdown)
    assert len(service.list_history()) == 1
    at.run()
    assert len(at.chat_message) == 2
    assert len(service.list_history()) == 1


def test_team_and_human_approval(service):
    at = start(service)
    at.text_area[0].input(REQUEST)
    button(at, "Запустити команду").click().run()
    assert not at.exception
    assert any("FROM node:" in block.value for block in at.code)
    assert any("node_modules" in block.value for block in at.code)
    save = button(at, "Зберегти в Obsidian (Inbox)")
    assert save.disabled
    at.text_input[0].input("Чумак").run()
    assert button(at, save.label).disabled
    at.checkbox[0].check().run()
    assert not button(at, save.label).disabled
    button(at, save.label).click().run()
    assert not at.exception
    assert any("Збережено" in item.value for item in at.success)
    assert service.list_history()[0]["saved_path"]


def test_session_limit(service):
    at = start(service)
    at.session_state["team_runs"] = 10
    at.run()
    assert button(at, "Запустити команду").disabled


def test_missing_config(monkeypatch, tmp_path):
    import streamlit as st
    import workbench.service as service_module
    st.cache_resource.clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr(service_module, "load_dotenv", lambda: None)
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert any("Не вдалося запустити сервіс" in item.value for item in at.error)


def test_demo_app_without_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    path = str(Path(__file__).parent / "demo_app.py")
    at = AppTest.from_file(path, default_timeout=60).run()
    assert not at.exception
    assert len(at.tabs) == 3
    assert any("Демонстраційний режим" in item.value for item in at.info)
