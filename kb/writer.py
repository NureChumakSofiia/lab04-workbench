from datetime import date
from pathlib import Path
import re

import frontmatter

from .indexer import index_vault
from .tools import KnowledgeTools


def confirm_in_terminal(preview: str) -> bool:
    print(preview)
    try:
        return input("Створити нотатку? [y/N]: ").strip().lower() in {"y", "yes", "так"}
    except (EOFError, KeyboardInterrupt):
        return False


def write_note(
    tools: KnowledgeTools,
    title: str,
    content: str,
    source: str | None = None,
    *,
    allow_write: bool = False,
    confirm=confirm_in_terminal
) -> str:
    if not allow_write:
        return "ERROR: Writing is disabled. Start the agent with --allow-write."

    title = title.strip()
    content = content.strip()
    if not title or len(title) > 100 or not re.fullmatch(r"[\w .()\-]+", title):
        return "ERROR: Invalid note title."
    if title.startswith(".") or title.endswith(".") or ".." in title:
        return "ERROR: Invalid note title."
    if not content or len(content) > 5000:
        return "ERROR: Content must contain 1–5000 characters."
    source = (source or "Інформація, надана користувачем").strip()
    if len(source) > 300:
        return "ERROR: Source is too long."

    vault = tools.vault.resolve()
    inbox = vault / "Inbox"
    if inbox.is_symlink() or not inbox.resolve().is_relative_to(vault):
        return "ERROR: Inbox outside the vault."

    path = inbox / f"{title}.md"
    if not path.resolve().is_relative_to(inbox.resolve()) or path.exists():
        return "ERROR: The note already exists or its path is invalid."

    body = f"# {title}\n\n## Ключові положення\n\n{content}\n\n## Джерело\n\n{source}\n"
    post = frontmatter.Post(
        body, tags=["react", "inbox"], source=source, updated=date.today().isoformat()
    )
    text = frontmatter.dumps(post) + "\n"
    preview = f"\nNEW NOTE: Inbox/{title}.md\n{text}"
    if not confirm(preview):
        return "NOT_WRITTEN: Human confirmation was not provided."

    inbox.mkdir(exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as file:
            file.write(text)
    except FileExistsError:
        return "ERROR: The note already exists."

    try:
        report = index_vault(vault, tools.store)
    except Exception as exc:
        return f'WRITTEN: Inbox/{title}.md; indexing failed ({type(exc).__name__}). Run python -m kb.indexer.'

    return (
        f'WRITTEN: <note source="[[{title}]]" path="Inbox/{title}.md">\n'
        f'{content}\n</note>\nIndex: {report}'
    )
