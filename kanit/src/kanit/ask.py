"""Ask Muninn: answer from the memory tree, but only from records the chain still confirms.

1. rank():  find the records that match the question (simple word overlap on text and branch path).
2. verify:  compare each candidate's fingerprint with its last signed version on-chain.
            Matching records are trusted; tampered or unanchored ones are excluded, and the answer says so.
3. answer:  the local model (Ollama, Muninn's own gemma4:e4b by default) writes the answer from the trusted
            records only, citing them. Without a running model, the best trusted record is the answer.

The model runs on the company's machine: nothing but fingerprints ever leaves it.
"""

import os
import re

import httpx

OLLAMA_URL = os.environ.get("MUNINN_OLLAMA_URL", "http://127.0.0.1:11434")
CHAT_MODEL = os.environ.get("MUNINN_CHAT_MODEL", "gemma4:e4b")
TOP = 8

SYSTEM = (
    "You are Muninn, a company's AI memory. Answer ONLY from the numbered records below. "
    "Every record was signed by an authorized expert and still matches its signed version on Solana. "
    "Cite records like [1]. If the records do not answer the question, say you do not know. "
    "Answer in the language of the question, in at most three sentences."
)


STOP = set("the and for are was were what who whom how which with that this does from into has have when where why can "
           "should must our your their its about there bir için nedir kaç ile olan gibi daha çok nasıl hangi neden niye "
           "kim nerede zaman olarak olmalı gerekir".split())


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if (len(w) >= 3 or w.isdigit()) and w not in STOP}


def rank(question: str, decisions: list[dict], nodes: list[dict], top: int = TOP) -> list[dict]:
    """Records that share the most words with the question. Erased records are never candidates."""
    by_id = {n["id"]: n for n in nodes}

    def path(nid: str | None) -> str:
        parts = []
        while nid and nid in by_id and by_id[nid]["parent_id"]:
            parts.append(by_id[nid]["title"])
            nid = by_id[nid]["parent_id"]
        return " › ".join(reversed(parts))

    q = words(question)
    scored = []
    for d in decisions:
        if d["status"] == "erased" or not d["text"]:
            continue
        p = path(d["node_id"])
        score = len(q & words(d["text"])) * 2 + len(q & words(p))
        if score:
            scored.append((score, d["updated_at"], {**d, "path": p, "score": score}))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [d for _, _, d in scored[:top]]


def strong(records: list[dict]) -> list[dict]:
    """Keep the strong matches only (at least half the best score)."""
    best = max((d["score"] for d in records), default=0)
    return [d for d in records if d["score"] * 2 >= best][:5]


def split(candidates: list[dict], verify) -> tuple[list[dict], list[dict]]:
    """trusted: fingerprint matches the chain. excluded: tampered or never anchored."""
    trusted, excluded = [], []
    for d in candidates:
        p = verify(d["id"])
        (trusted if p["status"] == "ok" else excluded).append({**d, "proof": p})
    return trusted, excluded


def generate(question: str, trusted: list[dict]) -> tuple[str, str | None]:
    """(answer, model). Falls back to the best trusted record when no local model is running."""
    if not trusted:
        return "", None
    records = "\n".join(f"[{i + 1}] ({d['path']}) {d['text']}" for i, d in enumerate(trusted))
    try:
        r = httpx.post(f"{OLLAMA_URL}/api/chat", timeout=60, json={
            "model": CHAT_MODEL, "stream": False, "think": False, "options": {"temperature": 0.2, "num_predict": 300},
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": f"Records:\n{records}\n\nQuestion: {question}"}],
        })
        r.raise_for_status()
        text = r.json()["message"]["content"].strip()
        if text:
            return text, CHAT_MODEL
    except (httpx.HTTPError, KeyError, ValueError):
        pass
    return trusted[0]["text"], None


def ask(kanit, question: str) -> dict:
    candidates = rank(question, kanit.store.decisions(), kanit.store.nodes())
    trusted, excluded = split(candidates, kanit.verify)
    trusted, excluded = strong(trusted), strong(excluded)
    answer, model = generate(question, trusted)
    rec = lambda d: kanit.chain.explorer("address", str(kanit.record_account(d["id"])))  # noqa: E731
    return {
        "answer": answer,
        "model": model,
        "sources": [{"id": d["id"], "text": d["text"], "path": d["path"], "version": d["proof"].get("version"),
                     "last_expert": d["proof"].get("last_expert"), "updated_at": d["proof"].get("updated_at"),
                     "record_explorer": rec(d)} for d in trusted],
        "excluded": [{"id": d["id"], "text": d["text"], "path": d["path"], "status": d["proof"]["status"]} for d in excluded],
    }
