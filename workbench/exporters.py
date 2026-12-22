import json
import re
from datetime import date
from pathlib import Path


def export_artifacts(draft: dict) -> dict[str, str]:
    result = {}
    for name, key in (("Dockerfile", "dockerfile"), (".dockerignore", "dockerignore")):
        text = draft.get(key, "").strip()
        if text:
            result[name] = text + "\n"
    return result


def to_vault_note(report: str, run_id: str, reviewer: str) -> str:
    return (
        '---\ntags: [docker, deployment, approved]\n'
        f'source: "workbench run {run_id}"\n'
        f'approved_by: {json.dumps(reviewer, ensure_ascii=False)}\n'
        f'updated: {date.today().isoformat()}\n---\n\n{report}\n'
    )


def save_to_vault(vault: Path, text: str, title: str) -> Path:
    vault = vault.resolve()
    inbox = vault / "Inbox"
    if inbox.is_symlink() or not inbox.resolve().is_relative_to(vault):
        raise ValueError("Небезпечний шлях до Inbox")
    inbox.mkdir(exist_ok=True)
    name = re.sub(r"[^\w\s-]", "", title).strip()[:80] or "Dockerfile"
    for index in range(1, 10000):
        suffix = "" if index == 1 else f" ({index})"
        path = inbox / f"{name}{suffix}.md"
        try:
            with path.open("x", encoding="utf-8") as file:
                file.write(text)
            return path
        except FileExistsError:
            continue
    raise RuntimeError("Неможливо створити унікальну нотатку")
