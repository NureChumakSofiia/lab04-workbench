import pandas as pd
import streamlit as st

from workbench.service import ConfigError, build_service


MAX_TEAM_RUNS = 10
NODE_LABELS = {
    "intake": "Перевірка запиту",
    "retrieve_context": "Пошук контексту в базі знань",
    "dockerfile_writer": "Створення Dockerfile та .dockerignore",
    "format_check": "Перевірка формату",
    "security_reviewer": "Перевірка безпеки",
    "size_optimizer": "Оптимізація розміру",
    "reviews": "Збирання результатів перевірок",
    "devops_lead": "Остаточне рішення",
    "gate": "Контроль рішення",
    "publish": "Формування звіту",
    "reject": "Відхилення запиту",
}


@st.cache_resource
def cached_service():
    return build_service()


def get_service():
    if "service" in st.session_state:
        return st.session_state["service"]
    try:
        return cached_service()
    except ConfigError as exc:
        st.error(f"Не вдалося запустити сервіс: {exc}")
    except Exception as exc:
        st.error(f"Не вдалося запустити сервіс ({type(exc).__name__}).")
    st.info("Перевірте .env, сховище Obsidian та індекс Chroma. Для запуску без ключа використайте демонстраційний режим.")
    return None


def error_message(exc):
    if isinstance(exc, ValueError):
        return str(exc)
    return f"Помилка виконання ({type(exc).__name__}). Перевірте конфігурацію та квоту Gemini."


def progress_label(event):
    node = event["node"].split("@")[0]
    label = NODE_LABELS.get(node, NODE_LABELS.get(event["author"]))
    if label:
        route = f" — {event['route']}" if event["route"] else ""
        return label + route
    return ""


def rating(service, run_id):
    key = f"rating_{run_id}"

    def update():
        score = st.session_state.get(key)
        if score is not None:
            service.rate(run_id, score == 1)

    st.feedback("thumbs", key=key, on_change=update)


def render():
    st.set_page_config(page_title="Робоче місце DevOps-інженера", layout="wide")
    st.title("Робоче місце DevOps-інженера")
    service = get_service()
    if service is None:
        st.stop()
    if service.demo:
        st.info("Демонстраційний режим: підмінні моделі, локальна копія нотаток, без Gemini API.")
    state = st.session_state
    state.setdefault("messages", [])
    state.setdefault("team_runs", 0)

    tab_ask, tab_team, tab_history = st.tabs(
        ["База знань", "Команда агентів", "Історія і метрики"]
    )

    with tab_ask:
        for message in state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message.get("run_id"):
                    rating(service, message["run_id"])
        question = st.chat_input("Запитайте про React або розгортання", max_chars=2000)
        if question:
            state.messages.append({"role": "user", "content": question})
            try:
                with st.status("Пошук відповіді…", expanded=True) as status:
                    answer = service.ask(question, on_event=lambda e: status.write(
                        e["author"]) if e["author"] != "user" else None)
                    status.update(label="Відповідь готова", state="complete", expanded=False)
                content = answer.linked_text
                if answer.sources:
                    content += "\n\n**Знайдені джерела:**\n" + "\n".join(
                        f"- [{s['label']}]({s['url']}) — {s['path']}" for s in answer.sources
                    )
                if answer.invalid_citations:
                    content += "\n\n**Непідтверджені посилання:** " + ", ".join(answer.invalid_citations)
                state.messages.append({"role": "assistant", "content": content,
                                       "run_id": answer.run_id})
            except Exception as exc:
                state.messages.append({"role": "assistant", "content": error_message(exc)})
            st.rerun()

    with tab_team:
        if state.team_runs >= MAX_TEAM_RUNS:
            st.warning("Досягнуто ліміту запусків на сесію.")
        with st.form("team_form"):
            request = st.text_area(
                "Опис застосунку", height=110, max_chars=2000,
                placeholder="React на Vite, npm ci, каталог dist, Nginx, порт 8080.",
            )
            submitted = st.form_submit_button("Запустити команду",
                                               disabled=state.team_runs >= MAX_TEAM_RUNS)
        if submitted:
            if len(request.strip()) < 15:
                st.warning("Опишіть застосунок детальніше (від 15 символів).")
            else:
                state.team_runs += 1
                try:
                    with st.status("Команда працює…", expanded=True) as status:
                        def show(event):
                            label = progress_label(event)
                            if label:
                                status.write(label)
                        state.last_run = service.run_team(request.strip(), on_event=show)
                        status.update(label="Команда завершила роботу", state="complete", expanded=False)
                except Exception as exc:
                    st.error(error_message(exc))
        run = state.get("last_run")
        if run:
            info = run.result.state
            cols = st.columns(4)
            cols[0].metric("Чернеток", info.get("drafts", 0))
            cols[1].metric("Викликів LLM", sum(run.result.llm_calls.values()))
            cols[2].metric("Токенів", run.result.tokens)
            cols[3].metric("Час, с", run.result.seconds)
            with st.expander("Хід роботи агентів"):
                for event in run.result.trace:
                    label = progress_label(event)
                    if label:
                        st.write(f"{event['t']:.2f} с — {label}")
            with st.expander("Контекст з бази знань"):
                st.text(info.get("kb_context") or "Контекст відсутній")
            if info.get("stop_reason") != "approved":
                st.warning(f"Результат потребує перевірки: {info.get('stop_reason', '—')}.")
            artifacts = service.export_artifacts(run)
            for name, language in (("Dockerfile", "dockerfile"), (".dockerignore", "text")):
                if name in artifacts:
                    st.subheader(name)
                    st.code(artifacts[name], language=language)
                    st.download_button(f"Завантажити {name}", artifacts[name], file_name=name,
                                       mime="text/plain", key=f"download_{name}")
            with st.expander("Звіт і результати перевірок"):
                st.markdown(run.report)
            if set(artifacts) == {"Dockerfile", ".dockerignore"} and info.get("stop_reason") != "invalid_format":
                st.subheader("Перевірка людиною")
                saved = service.saved_path(run.run_id)
                if saved:
                    st.success(f"Збережено: Inbox/{saved.split('/')[-1]}")
                else:
                    reviewer = st.text_input("Ім'я рецензента", key=f"reviewer_{run.run_id}")
                    confirmed = st.checkbox("Я перевірила Dockerfile та .dockerignore",
                                            key=f"confirm_{run.run_id}")
                    if st.button("Зберегти в Obsidian (Inbox)",
                                 disabled=not (confirmed and reviewer.strip())):
                        try:
                            result = service.save_result(run, reviewer, confirmed)
                            state.index_warning = result.index_warning
                            st.rerun()
                        except Exception as exc:
                            st.error(error_message(exc))
                if state.get("index_warning") and saved:
                    st.warning(state.index_warning)
            rating(service, run.run_id)

    with tab_history:
        summary = service.summary()
        cols = st.columns(5)
        cols[0].metric("Запусків", summary["runs"])
        cols[1].metric("Сер. викликів LLM", round(summary["avg_calls"] or 0, 1))
        cols[2].metric("Сер. час, с", round(summary["avg_seconds"] or 0, 1))
        share = summary["positive_share"]
        cols[3].metric("Позитивних оцінок", "—" if share is None else f"{share:.0%}")
        cols[4].metric("Збережено", summary["saved"] or 0)
        rows = service.list_history()
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True)
            st.download_button("Експорт CSV", service.history_csv(), file_name="runs.csv",
                               mime="text/csv")
            with st.expander("Переглянути та оцінити попередній запуск"):
                labels = {
                    row["id"]: f"{row['created']} · {row['kind']} · {row['input'][:70]}"
                    for row in rows
                }
                selected = st.selectbox("Запуск", list(labels), format_func=labels.get,
                                        key="history_selection")
                detail = service.get_run(selected)
                st.markdown(detail["output"])
                cols = st.columns(2)
                if cols[0].button("Корисний результат", key="history_positive"):
                    service.rate(selected, True)
                    st.rerun()
                if cols[1].button("Некорисний результат", key="history_negative"):
                    service.rate(selected, False)
                    st.rerun()
                if detail["rating"] is not None:
                    st.caption("Поточна оцінка: " + ("позитивна" if detail["rating"] else "негативна"))
        else:
            st.caption("Запусків ще немає.")

    with st.sidebar:
        st.caption("Етап ЖЦ ПЗ: розгортання")
        st.metric("Запусків команди в сесії", f"{state.team_runs} / {MAX_TEAM_RUNS}")
        st.caption(f"Сховище Obsidian: {service.vault_name}")
        if service.demo:
            st.caption("Для відкриття посилань додайте цей каталог як сховище в Obsidian:")
            st.code(str(service.vault), language=None)


if __name__ == "__main__":
    render()
