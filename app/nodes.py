import re

from google.adk import Context, Event


MAX_DRAFTS = 2
MAX_REQUEST_CHARS = 2000


def as_text(node_input) -> str:
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


def intake(ctx: Context, node_input) -> Event:
    text = as_text(node_input).strip()

    for key in ("draft", "security_review", "size_review", "verdict"):
        ctx.state[key] = {}

    ctx.state["kb_context"] = ""
    ctx.state["drafts"] = 0
    ctx.state["feedback"] = ""
    ctx.state["format_issues"] = []
    ctx.state["stop_reason"] = ""
    ctx.state["report"] = ""

    if len(text) < 15:
        return Event(
            route="reject",
            output="Опишіть застосунок детальніше."
        )

    if len(text) > MAX_REQUEST_CHARS:
        return Event(
            route="reject",
            output="Запит занадто довгий."
        )

    ctx.state["request"] = text

    return Event(route="ok", output=text)


def normalize_draft(draft: dict) -> dict:
    normalized = dict(draft)
    for key in ("dockerfile", "dockerignore"):
        content = normalized.get(key, "")
        if isinstance(content, list):
            normalized[key] = "\n".join(content)
        elif not isinstance(content, str):
            normalized[key] = ""
    return normalized


def format_issues(draft: dict) -> list[str]:
    draft = normalize_draft(draft)
    issues = []
    dockerfile = draft.get("dockerfile", "")
    if not draft.get("dockerignore", "").strip():
        issues.append("Не створено .dockerignore.")

    dockerfile = re.sub(r"\\\s*\n", " ", dockerfile)

    lines = [
        line.strip()
        for line in dockerfile.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    stages = [
        i for i, line in enumerate(lines)
        if re.match(r"^FROM\s+", line, re.IGNORECASE)
    ]

    if len(stages) < 2:
        issues.append("Не використано багатоетапне збирання.")

    aliases = set()

    for i in stages:
        parts = [
            p for p in lines[i].split()[1:]
            if not p.startswith("--")
        ]

        if not parts:
            issues.append("Не вказано базовий образ.")
            continue

        image = parts[0]
        image_name = image.split("@")[0].rsplit("/", 1)[-1]

        if image.lower() not in aliases and image != "scratch":
            if (
                ":" not in image_name
                or image_name.rsplit(":", 1)[-1].lower() == "latest"
                or "$" in image
            ):
                issues.append(f"Нефіксований тег образу: {image}.")

        if len(parts) >= 3 and parts[-2].upper() == "AS":
            aliases.add(parts[-1].lower())

    users = []

    if stages:
        for line in lines[stages[-1] + 1:]:
            if re.match(r"^USER\s+", line, re.IGNORECASE):
                users.append(line.split()[1].split(":")[0])

    if (
        not users
        or users[-1].lower() == "root"
        or re.fullmatch(r"0+", users[-1])
        or "$" in users[-1]
    ):
        issues.append(
            "Не визначено непривілейованого користувача "
            "для фінального етапу."
        )

    return issues


def format_check(ctx: Context, node_input) -> Event:
    ctx.state["drafts"] += 1

    draft = normalize_draft(node_input or {})
    ctx.state["draft"] = draft
    issues = format_issues(draft)
    ctx.state["format_issues"] = issues

    ctx.state["security_review"] = {}
    ctx.state["size_review"] = {}
    ctx.state["verdict"] = {}

    if issues:
        if ctx.state["drafts"] < MAX_DRAFTS:
            ctx.state["feedback"] = "; ".join(issues)
            return Event(route="fix", output=issues)

        ctx.state["stop_reason"] = "invalid_format"
        ctx.state["verdict"] = {
            "decision": "REVISE",
            "comments": issues
        }

        return Event(route="publish", output=draft)

    return Event(route="ok", output=draft)


def gate(ctx: Context, node_input) -> Event:
    verdict = node_input or {}

    if verdict.get("decision") == "APPROVE":
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output=verdict)

    if ctx.state["drafts"] >= MAX_DRAFTS:
        ctx.state["stop_reason"] = "max_drafts"
        return Event(route="publish", output=verdict)

    ctx.state["feedback"] = "; ".join(
        verdict.get("comments", [])
    )

    return Event(route="revise", output=verdict)


def render_report(state: dict) -> str:
    draft = state.get("draft") or {}
    security = state.get("security_review") or {}
    size = state.get("size_review") or {}
    verdict = state.get("verdict") or {}

    lines = [
        "# Dockerfile",
        "",
        "```dockerfile",
        draft.get("dockerfile", ""),
        "```",
        "",
        "## .dockerignore",
        "",
        "```text",
        draft.get("dockerignore", ""),
        "```",
        "",
        "## Припущення",
        *[f"- {a}" for a in draft.get("assumptions", [])],
        "",
        "## Детерміновані перевірки",
        *(
            [f"- {i}" for i in state.get("format_issues", [])]
            or ["Усі обов'язкові перевірки пройдено."]
        ),
        "",
        "## Перевірка безпеки",
        f"Оцінка: {security.get('score', '—')}/5",
        *[f"- {i}" for i in security.get("issues", [])],
        *[f"- {r}" for r in security.get("recommendations", [])],
        "",
        "## Оптимізація розміру",
        f"Оцінка: {size.get('score', '—')}/5",
        *[f"- {i}" for i in size.get("issues", [])],
        *[f"- {r}" for r in size.get("recommendations", [])],
        "",
        "## Остаточне рішення",
        f"Рішення: {verdict.get('decision', '—')}",
        f"Кількість чернеток: {state.get('drafts', 0)}",
        f"Причина зупинки: {state.get('stop_reason', '—')}",
        *[f"- {c}" for c in verdict.get("comments", [])],
    ]

    return "\n".join(lines)


def publish(ctx: Context, node_input) -> Event:
    report = render_report(ctx.state.to_dict())
    ctx.state["report"] = report

    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    ctx.state["stop_reason"] = "rejected"
    return Event(
        message=f"Запит відхилено: {node_input}",
        output=None
    )