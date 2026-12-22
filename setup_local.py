from pathlib import Path
from shutil import copytree, ignore_patterns

from dotenv import dotenv_values, set_key


ROOT = Path(__file__).resolve().parent
LAB2 = ROOT.parent / "lab02-knowledge" / "kb-agent"
LAB3 = ROOT.parent / "lab03-mas" / "dockerfile-team"
ENV = ROOT / ".env"


def main():
    old = dotenv_values(LAB2 / ".env") if (LAB2 / ".env").exists() else {}
    other = dotenv_values(LAB3 / ".env") if (LAB3 / ".env").exists() else {}
    existing = dotenv_values(ENV) if ENV.exists() else {}
    key = (existing.get("GEMINI_API_KEY") or existing.get("GOOGLE_API_KEY")
           or old.get("GEMINI_API_KEY") or old.get("GOOGLE_API_KEY")
           or other.get("GEMINI_API_KEY") or other.get("GOOGLE_API_KEY"))
    if not key:
        raise SystemExit("Ключ Gemini не знайдено. Створіть .env на основі .env.example.")
    vault = Path(old.get("OBSIDIAN_VAULT") or ROOT.parent / "kb-vault").expanduser()
    if not vault.is_absolute():
        vault = LAB2 / vault
    vault = vault.resolve()
    if not vault.is_dir() and (ROOT.parent / "kb-vault").is_dir():
        vault = ROOT.parent / "kb-vault"
    if not vault.is_dir():
        raise SystemExit("Сховище Obsidian не знайдено. Перевірте OBSIDIAN_VAULT у ЛР 2.")
    chroma = Path(old.get("CHROMA_PATH") or LAB2 / "chroma_data").expanduser()
    if not chroma.is_absolute():
        chroma = LAB2 / chroma
    chroma = chroma.resolve()
    target_vault = ROOT.parent / "kb-vault-lab04"
    target_chroma = ROOT / "chroma_data"
    if target_vault.resolve() == vault or target_chroma.resolve() == chroma:
        raise SystemExit("ЛР 4 не повинна використовувати оригінальні каталоги ЛР 2.")
    if not target_vault.exists():
        copytree(vault, target_vault, ignore=ignore_patterns(".DS_Store"))
        print("Створено копію сховища: kb-vault-lab04")
    elif not target_vault.is_dir() or target_vault.is_symlink():
        raise SystemExit("Неприпустимий шлях копії сховища.")
    else:
        print("Копія сховища вже існує; не перезаписано.")
    if not target_chroma.exists():
        if chroma.is_dir():
            copytree(chroma, target_chroma)
            print("Створено копію індексу Chroma.")
        else:
            target_chroma.mkdir()
            print("Вихідний індекс відсутній; новий індекс буде побудовано.")
    elif not target_chroma.is_dir() or target_chroma.is_symlink():
        raise SystemExit("Неприпустимий шлях копії індексу.")
    else:
        print("Копія індексу вже існує; не перезаписано.")
    template = dotenv_values(ROOT / ".env.example")
    values = {**template, **{k: old[k] for k in (
        "KB_COLLECTION", "EMBED_MODEL", "EMBED_DIM", "KB_MAX_DISTANCE", "KB_TOP_K"
    ) if old.get(k)}}
    values.update(
        GEMINI_API_KEY=key, GEMINI_MODEL=existing.get("GEMINI_MODEL") or "gemini-3.1-flash-lite",
        OBSIDIAN_VAULT=str(target_vault), OBSIDIAN_VAULT_NAME=target_vault.name,
        CHROMA_PATH=str(target_chroma), WORKBENCH_DB=str(ROOT / "workbench.db")
    )
    if not ENV.exists():
        ENV.touch(mode=0o600)
    for k, v in values.items():
        set_key(str(ENV), k, str(v))
    print("Налаштовано .env (ключ не виводиться).")
    folder = target_vault / "Розгортання"
    folder.mkdir(exist_ok=True)
    for note in (ROOT / "notes").glob("*.md"):
        target = folder / note.name
        if not target.exists():
            target.write_bytes(note.read_bytes())
            print(f"Додано нотатку: {target.name}")
        else:
            print(f"Нотатка вже існує: {target.name}")
    print("Копії сховища та індексу підключено. Запустіть інкрементну індексацію.")


if __name__ == "__main__":
    main()
