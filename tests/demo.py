import shutil
import tempfile
from pathlib import Path

from app.agent import build_workflow
from app.kb_assistant import build_kb_assistant
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import KnowledgeStore
from kb.tools import KnowledgeTools
from tests.fixtures import GOOD, SEC, SIZE, APPROVE, WRITER, SECURITY, OPTIMIZER, LEAD
from tests.scripted import ScriptedLlm, DemoKbLlm
from workbench.service import WorkbenchService
from workbench.storage import HistoryStore


def make_demo_service(tmp: Path | None = None):
    tmp = tmp or Path(tempfile.mkdtemp(prefix="workbench-demo-"))
    vault = tmp / "demo-vault"
    shutil.copytree(Path(__file__).parent / "vault", vault)
    store = KnowledgeStore(HashEmbedder(), "demo_kb", tmp / "chroma")
    index_vault(vault, store)
    tools = KnowledgeTools(store, vault, top_k=4, max_distance=0.9)
    team_model = ScriptedLlm(model="demo", script={
        WRITER: [{**GOOD, "dockerfile": GOOD["dockerfile"].splitlines(),
                  "dockerignore": GOOD["dockerignore"].splitlines()}], SECURITY: [SEC], OPTIMIZER: [SIZE], LEAD: [APPROVE],
    })
    return WorkbenchService(
        build_workflow(team_model, kb_search=tools.search_knowledge),
        build_kb_assistant(DemoKbLlm(model="demo"), tools),
        HistoryStore(tmp / "history.db"), vault, "demo-vault", tools=tools, demo=True,
    )
