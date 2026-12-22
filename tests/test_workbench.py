import csv
import io
from pathlib import Path

import pytest

from app.nodes import format_issues
from tests.fixtures import GOOD, REQUEST
from workbench.exporters import export_artifacts, save_to_vault, to_vault_note
from workbench.storage import HistoryStore


def test_export_dockerfile():
    result = export_artifacts(GOOD)
    assert result["Dockerfile"].startswith("FROM node:")
    assert result["Dockerfile"].endswith("\n")


def test_export_dockerignore():
    assert "node_modules" in export_artifacts(GOOD)[".dockerignore"]
    assert format_issues(GOOD) == []


def test_missing_dockerignore_detected():
    assert any("dockerignore" in item for item in format_issues({
        "dockerfile": GOOD["dockerfile"]
    }))


def test_note_no_overwrite(tmp_path):
    first = save_to_vault(tmp_path, "перший", "Результат")
    second = save_to_vault(tmp_path, "другий", "Результат")
    assert first != second
    assert first.read_text() == "перший"
    assert second.parent == tmp_path / "Inbox"


def test_note_metadata():
    assert 'approved_by: "Чумак"' in to_vault_note("report", "abc", "Чумак")


def test_history_metrics_and_csv(tmp_path):
    history = HistoryStore(tmp_path / "history.db")
    run1 = history.add("ask", "питання", "відповідь", 2, 30, 2.0)
    run2 = history.add("team", "запит", "звіт", 4, 70, 4.0)
    history.rate(run1, 1)
    history.rate(run2, 0)
    history.mark_saved(run2, "Inbox/test.md")
    summary = history.summary()
    assert summary["runs"] == 2
    assert summary["avg_calls"] == 3
    assert summary["avg_seconds"] == 3
    assert summary["tokens"] == 100
    assert summary["positive_share"] == 0.5
    assert summary["saved"] == 1
    assert len(list(csv.DictReader(io.StringIO(history.csv())))) == 2


def test_team_uses_context(service):
    events = []
    run = service.run_team(REQUEST, events.append)
    assert "Контейнеризація React" in run.result.state["kb_context"]
    assert any(e["node"].startswith("retrieve_context") for e in events)
    assert set(run.artifacts) == {"Dockerfile", ".dockerignore"}
    assert run.result.state["stop_reason"] == "approved"
    assert len(run.result.llm_calls) == 4
    assert service.get_run(run.run_id)["stop_reason"] == "approved"


def test_ask_verified_sources(service):
    answer = service.ask("Які вимоги до Dockerfile для React?")
    assert answer.sources
    assert answer.invalid_citations == []
    assert any("Контейнеризація React#" in s["label"] for s in answer.sources)
    assert "obsidian://open?vault=demo-vault" in answer.linked_text
    assert service.get_run(answer.run_id)["kind"] == "ask"


def test_save_requires_reviewer(service):
    run = service.run_team(REQUEST)
    with pytest.raises(ValueError):
        service.save_result(run, " ", True)
    assert service.saved_path(run.run_id) is None


def test_save_requires_confirmation(service):
    run = service.run_team(REQUEST)
    with pytest.raises(ValueError):
        service.save_result(run, "Чумак", False)
    assert service.saved_path(run.run_id) is None


def test_save_approved_result(service):
    run = service.run_team(REQUEST)
    result = service.save_result(run, "Чумак", True)
    path = result.path
    assert path.parent.name == "Inbox"
    assert "approved_by: \"Чумак\"" in path.read_text()
    assert service.saved_path(run.run_id) == str(path)
    assert not result.index_warning
    assert service.tools.store.indexed_hashes().get(path.relative_to(service.vault).as_posix())
    with pytest.raises(ValueError):
        service.save_result(run, "Чумак", True)


def test_rejected_request(service):
    run = service.run_team("React")
    assert run.result.state["stop_reason"] == "rejected"
    assert run.artifacts == {}


def test_unverified_citation(service):
    from app.kb_assistant import build_kb_assistant
    from tests.scripted import ToolCallingLlm

    model = ToolCallingLlm(
        model="scripted",
        calls=[("search_knowledge", {"query": "Dockerfile React"})],
        answer="Непідтверджене твердження [[Відсутня нотатка#Розділ]].",
    )
    service.kb_agent = build_kb_assistant(model, service.tools)
    answer = service.ask("Які правила Dockerfile?")
    assert answer.sources
    assert answer.invalid_citations == ["Відсутня нотатка#Розділ"]
    assert "[Відсутня нотатка#Розділ](obsidian://" not in answer.linked_text


def test_draft_line_arrays():
    from app.nodes import normalize_draft
    from app.schemas import DockerfileDraft

    structured = DockerfileDraft(
        dockerfile=GOOD["dockerfile"].splitlines(),
        dockerignore=GOOD["dockerignore"].splitlines(),
        assumptions=GOOD["assumptions"],
    )
    draft = normalize_draft(structured.model_dump())
    assert draft["dockerfile"] == GOOD["dockerfile"]
    assert draft["dockerignore"].splitlines() == GOOD["dockerignore"].splitlines()
    assert not format_issues(draft)
    assert format_issues({"dockerfile": " ".join(structured.dockerfile),
                          "dockerignore": " ".join(structured.dockerignore)})
