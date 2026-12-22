import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

from .exporters import export_artifacts, save_to_vault, to_vault_note
from .runner import RunResult, run_agent
from .storage import HistoryStore


SOURCE = re.compile(r'source="\[\[([^\]]+)\]\]" path="([^"]+)"')
CITATION = re.compile(r"\[\[([^\]]+)\]\]")


class ConfigError(RuntimeError):
    pass


@dataclass
class Answer:
    run_id: str
    text: str
    sources: list[dict]
    invalid_citations: list[str]
    result: RunResult

    @property
    def linked_text(self):
        urls = {s["label"]: s["url"] for s in self.sources}
        return CITATION.sub(
            lambda m: f"[{m[1]}]({urls[m[1]]})" if m[1] in urls else m[0],
            self.text,
        )


@dataclass
class TeamRun:
    run_id: str
    draft: dict
    report: str
    artifacts: dict[str, str]
    result: RunResult


@dataclass
class SavedNote:
    path: Path
    index_warning: str = ""


class WorkbenchService:
    def __init__(self, team_agent, kb_agent, history: HistoryStore, vault: Path,
                 vault_name: str, tools=None, demo=False):
        self.team_agent = team_agent
        self.kb_agent = kb_agent
        self.history = history
        self.vault = vault
        self.vault_name = vault_name
        self.tools = tools
        self.demo = demo

    def sources(self, fragments: list[str]):
        found = {}
        for fragment in fragments:
            for label, path in SOURCE.findall(fragment):
                found[label] = path
        return [
            {"label": label, "path": path,
             "url": f"obsidian://open?vault={quote(self.vault_name, safe='')}&file={quote(path, safe='')}"}
            for label, path in found.items()
        ]

    def ask(self, question, on_event=None):
        question = question.strip()
        if not question or len(question) > 2000:
            raise ValueError("Введіть запитання (1–2000 символів).")
        result = run_agent(self.kb_agent, question, on_event)
        if not result.final_text.strip():
            raise RuntimeError("Відповідь моделі відсутня.")
        sources = self.sources(result.tool_outputs)
        labels = {s["label"] for s in sources}
        invalid = sorted({c for c in CITATION.findall(result.final_text) if c not in labels})
        run_id = self.history.add(
            "ask", question, result.final_text, sum(result.llm_calls.values()),
            result.tokens, result.seconds, "completed",
            {"sources": sources, "invalid": invalid, "trace": result.trace},
        )
        return Answer(run_id, result.final_text, sources, invalid, result)

    def run_team(self, request, on_event=None):
        result = run_agent(self.team_agent, request, on_event)
        state = result.state
        draft = state.get("draft") or {}
        report = state.get("report") or result.final_text
        if not report:
            raise RuntimeError("Результат команди відсутній.")
        run_id = self.history.add(
            "team", request, report, sum(result.llm_calls.values()), result.tokens,
            result.seconds, state.get("stop_reason", ""),
            {"drafts": state.get("drafts"), "llm_calls": result.llm_calls,
             "kb_context": state.get("kb_context"), "trace": result.trace},
        )
        return TeamRun(run_id, draft, report, export_artifacts(draft), result)

    def export_artifacts(self, run: TeamRun):
        return run.artifacts.copy()

    def save_result(self, run: TeamRun, reviewer: str, confirmed: bool = False):
        if not reviewer.strip():
            raise ValueError("Вкажіть ім'я рецензента.")
        if not confirmed:
            raise ValueError("Потрібне явне підтвердження.")
        if set(run.artifacts) != {"Dockerfile", ".dockerignore"}:
            raise ValueError("Результат не містить обох файлів.")
        if run.result.state.get("stop_reason") == "invalid_format":
            raise ValueError("Неможливо зберегти результат, що не пройшов перевірку формату.")
        previous = self.history.get(run.run_id)
        if not previous:
            raise ValueError("Запуск відсутній у журналі.")
        if previous["saved_path"]:
            raise ValueError("Результат уже збережено.")
        note = to_vault_note(run.report, run.run_id, reviewer.strip())
        path = save_to_vault(self.vault, note, f"Dockerfile {run.run_id}")
        self.history.mark_saved(run.run_id, path)
        warning = ""
        if self.tools is not None:
            try:
                from kb.indexer import index_vault
                index_vault(self.vault, self.tools.store)
            except Exception:
                warning = "Нотатку збережено, але індекс не оновлено. Виконайте uv run python -m kb.indexer."
        return SavedNote(path, warning)

    def rate(self, run_id, positive: bool):
        self.history.rate(run_id, int(positive))

    def saved_path(self, run_id):
        row = self.history.get(run_id)
        return row["saved_path"] if row else None

    def list_history(self):
        return self.history.list()

    def summary(self):
        return self.history.summary()

    def history_csv(self):
        return self.history.csv()

    def get_run(self, run_id):
        return self.history.get(run_id)


def build_service():
    load_dotenv()
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        raise ConfigError("Не задано GEMINI_API_KEY у .env.")
    from app.agent import build_workflow, gemini
    from app.kb_assistant import build_kb_assistant
    from kb.config import load_config
    from kb.tools import build_tools

    try:
        cfg = load_config()
    except RuntimeError as exc:
        raise ConfigError(str(exc)) from exc
    if not (cfg.chroma_path / "chroma.sqlite3").is_file():
        raise ConfigError("Індекс Chroma не знайдено. Виконайте uv run python -m kb.indexer.")
    tools = build_tools()
    if not tools.store.count():
        raise ConfigError("Індекс Chroma порожній. Виконайте uv run python -m kb.indexer.")
    return WorkbenchService(
        build_workflow(gemini(), kb_search=tools.search_knowledge),
        build_kb_assistant(gemini(), tools),
        HistoryStore(os.getenv("WORKBENCH_DB", "workbench.db")),
        tools.vault, os.getenv("OBSIDIAN_VAULT_NAME", tools.vault.name), tools=tools,
    )
