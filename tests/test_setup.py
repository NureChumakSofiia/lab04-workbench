from dotenv import dotenv_values
import setup_local


def test_setup_uses_independent_copies(tmp_path, monkeypatch):
    root = tmp_path / "lab04-workbench"
    root.mkdir()
    lab2 = tmp_path / "lab02-knowledge" / "kb-agent"
    lab2.mkdir(parents=True)
    lab3 = tmp_path / "lab03-mas" / "dockerfile-team"
    original_vault = tmp_path / "kb-vault"
    original_vault.mkdir()
    (original_vault / "React.md").write_text("Оригінал")
    original_index = lab2 / "chroma_data"
    original_index.mkdir()
    (original_index / "chroma.sqlite3").write_bytes(b"fixture")
    (lab2 / ".env").write_text("GEMINI_API_KEY=test-key\n")
    (root / ".env.example").write_text("KB_COLLECTION=obsidian_kb\n")
    notes = root / "notes"
    notes.mkdir()
    (notes / "Docker.md").write_text("Нова нотатка")
    monkeypatch.setattr(setup_local, "ROOT", root)
    monkeypatch.setattr(setup_local, "LAB2", lab2)
    monkeypatch.setattr(setup_local, "LAB3", lab3)
    monkeypatch.setattr(setup_local, "ENV", root / ".env")
    setup_local.main()
    env = dotenv_values(root / ".env")
    clone = tmp_path / "kb-vault-lab04"
    local_index = root / "chroma_data"
    assert env["OBSIDIAN_VAULT"] == str(clone)
    assert env["OBSIDIAN_VAULT_NAME"] == clone.name
    assert env["CHROMA_PATH"] == str(local_index)
    assert (clone / "React.md").read_text() == "Оригінал"
    assert (clone / "Розгортання" / "Docker.md").exists()
    assert not (original_vault / "Розгортання").exists()
    assert (local_index / "chroma.sqlite3").read_bytes() == b"fixture"
    (local_index / "chroma.sqlite3").write_bytes(b"changed")
    setup_local.main()
    assert (local_index / "chroma.sqlite3").read_bytes() == b"changed"
    assert (original_index / "chroma.sqlite3").read_bytes() == b"fixture"
