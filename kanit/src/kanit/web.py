"""Demo server: the Muninn memory tree plus each record's on-chain proof. Listens on 127.0.0.1 only."""

from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import ask as asking
from . import chain as ch
from .service import Kanit

ACTIONS = {"edit": ch.EDIT, "approve": ch.APPROVE, "reject": ch.REJECT, "move": ch.MOVE}
INDEX = Path(__file__).parent / "static" / "index.html"

app = FastAPI(title="Muninn Proof")
app.mount("/static", StaticFiles(directory=INDEX.parent), name="static")
k: Kanit | None = None


def kanit() -> Kanit:
    global k
    if k is None:
        k = Kanit()
    return k


def ok(sig: str, **extra):
    return {"ok": True, "sig": sig, "explorer": kanit().chain.explorer("tx", sig), **extra}


@app.exception_handler(ch.ChainError)
def chain_error(_, e: ch.ChainError):
    return JSONResponse({"ok": False, "code": e.code})


@app.exception_handler(KeyError)
def not_found(_, e: KeyError):
    return JSONResponse({"ok": False, "code": str(e.args[0])}, status_code=404)


@app.get("/", response_class=HTMLResponse)
@app.get("/index.html", response_class=HTMLResponse)  # the pages link to each other by file name, as on GitHub Pages
def index():
    return INDEX.read_text(encoding="utf-8")


@app.get("/app.html", response_class=HTMLResponse)
def full_app():
    return (INDEX.parent / "app.html").read_text(encoding="utf-8")


@app.get("/api/state")
def state(ids: str | None = None):
    """ids=a,b limits the proofs to those records (the guided demo only needs its own two)."""
    kn = kanit()
    wanted = None if ids is None else {i for i in ids.split(",") if i}
    experts = []
    for name, key in kn.experts().items():
        info = kn.chain.expert_info(kn.org, kn.key(name).pubkey()) or {}
        experts.append({"name": name, "key": key, "active": info.get("active", False),
                        "changes": info.get("changes", 0), "explorer": kn.chain.explorer("address", key)})
    return {
        "org_name": kn.config.get("org_name"),
        "cluster": kn.chain.cluster,
        "org": str(kn.org),
        "org_explorer": kn.chain.explorer("address", str(kn.org)),
        "program_explorer": kn.chain.explorer("address", str(ch.PROGRAM_ID)),
        "experts": experts,
        "nodes": kn.store.nodes(),
        "decisions": [{**d, "proof": kn.verify(d["id"])} for d in kn.store.decisions() if wanted is None or d["id"] in wanted],
    }


@app.post("/api/decisions")
def create(expert: str = Body(), node_id: str = Body(), text: str = Body()):
    d, sig = kanit().create(expert, node_id, text.strip())
    return ok(sig, decision=d)


@app.post("/api/decisions/{did}/erase")
def erase(did: str, expert: str = Body(embed=True)):
    _, sig = kanit().erase(expert, did)
    return ok(sig)


@app.post("/api/decisions/{did}/tamper")
def tamper(did: str, text: str = Body(embed=True)):
    """Demo only: edits the database directly, bypassing the app (nothing goes on-chain)."""
    kanit().store.raw_update_text(did, text)
    return {"ok": True}


@app.post("/api/decisions/{did}/{action}")
def act(did: str, action: str, expert: str = Body(), text: str | None = Body(None), node_id: str | None = Body(None)):
    if action not in ACTIONS:
        raise HTTPException(404, "Unknown action")
    fields = {"text": text.strip()} if action == "edit" and text else {}
    if action == "move" and node_id:
        fields["node_id"] = node_id
    _, sig = kanit().change(expert, did, ACTIONS[action], **fields)
    return ok(sig)


@app.post("/api/ask")
def ask(question: str = Body(embed=True)):
    """Ask Muninn: the local model answers only from records whose fingerprint still matches the chain."""
    return asking.ask(kanit(), question.strip())


@app.get("/api/decisions/{did}/history")
def history(did: str):
    return kanit().history(did)


@app.post("/api/experts/{name}/revoke")
def revoke(name: str):
    return ok(kanit().revoke(name))


@app.post("/api/experts/{name}/reinstate")
def reinstate(name: str):
    return ok(kanit().reinstate(name))
