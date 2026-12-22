import argparse
from pathlib import Path

from workbench.service import build_service


QUESTIONS = [
    "Які правила багатоетапного збирання React-застосунку зафіксовано в базі?",
    "Що має містити .dockerignore для React?",
    "Для чого використовується useMemo?",
    "У чому призначення useCallback?",
    "Що таке props у React?",
    "Коли доцільно використовувати lazy loading?",
    "Як використовується useEffect?",
    "Що таке семантичний HTML?",
    "Як використовувати useState?",
    "Для чого потрібний useRef?",
]

REQUESTS = [
    "Створи Dockerfile і .dockerignore для React на Vite: npm ci, Node.js 22, каталог dist, Nginx, порт 8080, непривілейований користувач.",
    "Підготуй Dockerfile і .dockerignore для статичного фронтенду React на Vite: package-lock.json, npm run build, каталог dist, Nginx unprivileged 8080, кешування залежностей.",
    "Створи багатостадійний Dockerfile та .dockerignore для React SPA: Node 22, npm ci, npm run build, dist, Nginx 8080. Виключи .env, node_modules та .git.",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=10)
    args = parser.parse_args()
    service = build_service()
    rows = service.list_history()
    completed = [r for r in rows if r["stop_reason"] in
                 {"completed", "approved", "max_drafts", "invalid_format"}]
    done = len(completed)
    seen = {r["input"] for r in completed}
    team_count = sum(r["kind"] == "team" for r in completed)
    tasks = (
        [("team", request) for request in REQUESTS if request not in seen][:max(0, 3-team_count)]
        + [("ask", question) for question in QUESTIONS if question not in seen]
    )
    try:
        for kind, prompt in tasks:
            if done >= args.target:
                break
            print(f"[{done + 1}/{args.target}] {kind}: {prompt}", flush=True)
            result = service.run_team(prompt) if kind == "team" else service.ask(prompt)
            row = service.get_run(result.run_id)
            if row["stop_reason"] not in {"completed", "approved", "max_drafts", "invalid_format"}:
                print(f"Не завершено: {row['stop_reason']}", flush=True)
                continue
            done += 1
            print(f"  {row['seconds']} с; LLM: {row['llm_calls']}; токенів: {row['tokens']}", flush=True)
    except Exception as exc:
        print(f"Запуски призупинено: {type(exc).__name__}. Перевірте квоту або конфігурацію.", flush=True)
    finally:
        output = Path("eval/runs.csv")
        output.write_text(service.history_csv(), encoding="utf-8-sig")
        print(f"Завершених справжніх запусків: {done}. CSV: {output}")
    if done < args.target:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
