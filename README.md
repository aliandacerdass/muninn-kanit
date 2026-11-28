# Muninn Proof

**Muninn Proof records every change to a company's AI memory as an expert-signed Solana transaction for quality teams at manufacturers, so they can prove who changed what and when without the content ever leaving the company.**

| | |
|---|---|
| Live demo | https://aliandacerdass.github.io/muninn-kanit/ : a self-playing guided demo (one click, about a minute and a half), plus the full app (`app.html`). It runs as an in-browser simulation, see [What is simulated](#what-is-simulated). Run it locally against devnet for real transactions. |
| Demo video | https://youtu.be/sKH0o-nrT4g : 2:52, the story (0:00), the guided demo on devnet (1:16), the full app (2:07), on-chain proof and code (2:41) |
| Story (75 s) | https://aliandacerdass.github.io/muninn-kanit/film.html : a 75-second animated story of the problem and the product (→ / Space to step, `?auto` to play by itself) |
| Program (devnet) | `muninn_ledger` · Program ID [`HCRdCRKZBpKG6h47w4UTAaj6hZEJtVtm4q3kbNaA6qo5`](https://explorer.solana.com/address/HCRdCRKZBpKG6h47w4UTAaj6hZEJtVtm4q3kbNaA6qo5?cluster=devnet) · [deploy transaction](https://explorer.solana.com/tx/5ojVJThLhaeHPkX4Z3meXY5BAbKoeArpn1E33s21tkfGJF5wE4S6A4j1qR3zVDaE3y6MLRPSkjuBuTDiP9iz2j4L?cluster=devnet) |
| On-chain example | Demo organization [`AEFqHYLk…`](https://explorer.solana.com/address/AEFqHYLkVtBxu5xNQA6ThuaTcFrh7zdBBj91Ym7Vx7aP?cluster=devnet) (13 seeded records plus the ones the guided demo adds, every change signed) · an expert-signed [create](https://explorer.solana.com/tx/37k34FUPiEt4HPnGiuQVf9QWTXc97HJD1jHCb1PF1zasNctbc4ViWUDsQ1ztMoVw8QqGgv3rTYF83fAq2MesZL7y?cluster=devnet) and the [approval](https://explorer.solana.com/tx/Cn2sFoUhuhR8xezsqj32vxN24ohqn3qvv5Yz9arWjJeZJW1rkkJi2yVwMnLt4Nq7XUHFDMLkC2DzoYK6pSpp94Q?cluster=devnet) by a second expert |
| Repository | https://github.com/aliandacerdass/muninn-kanit |

## Problem

[Muninn](https://muninnhq.com) gives a company an expert-approved shared memory for its in-house AI assistant. Knowledge sits in a "memory tree" of branches and records, and experts add, correct and approve records.

Take a quality engineer at an automotive supplier. A record says "Mold K-12 cycle time is 42 s". Someone changes it to 45 s. Three months later a batch has defects and the audit asks:

- Who made this change?
- What exactly changed, and what was the previous value?
- When did it happen?
- Was the database edited later, behind the application's back?

Today the only evidence is the database's own log. Anyone with database access can rewrite that log too. The audited party writes its own report.

## What works today

- **Expert-signed changes.** Each expert signs with their own key; the design keeps that key on the expert's own device (in this demo one local server holds the demo keys, see [What is simulated](#what-is-simulated)). An admin binds each key to the organization on-chain. Every create, edit, approve, reject, move or erase is a Solana transaction signed by the expert's key.
- **Content stays in-house.** Only a salted fingerprint goes on-chain: `sha256(salt ‖ record)`. The text, the names and the raw record IDs do not.
- **Tamper detection.** "Verify" recomputes the fingerprint of each record in the database and compares it with the latest signed fingerprint on-chain. A record edited directly in the database shows as **Tampered**.
- **Tampered data cannot be extended.** A change must quote the current on-chain fingerprint (`prev_hash`). If the database was edited behind the app's back, the program rejects the next change with `StaleHead`.
- **Revocation.** The admin can revoke an expert. Their new changes are rejected (`ExpertInactive`); their past signatures stay attributable. The admin can also give the authorization back (`reinstate_expert`).
- **GDPR/KVKK erasure.** Erasing deletes the content and its salt on the device. The record is frozen on-chain (`RecordErased`), and its last fingerprint can no longer be linked to any text.
- **Full history.** The per-record version chain (who, when, which fingerprint) is read back from the `ChangeRecorded` events in the transaction logs, through an RPC node that keeps transaction history.
- **Ask Muninn (the AI memory).** Ask a question; Muninn ranks the matching records, checks each one's fingerprint against the chain, and the **local model** (Muninn's own `gemma4:e4b` via Ollama, on the company's machine) answers **only from the records the chain still confirms**, citing them. A record whose database text was secretly changed is left out, and the answer says so. If no model is running, the answer is the best verified record. Ranking is lexical (word overlap on the record text and its branch). Only verified records are given to the model; that it cites them is asked in the prompt, not enforced by code. See `kanit/src/kanit/ask.py`.
- **Memory tree graph.** The full app shows Muninn's memory tree (organization → areas → topics → records) as a live graph, each record coloured by its on-chain proof: matches the chain, tampered or erased. Click a record to open it.

## How it works

```mermaid
flowchart LR
  subgraph Device["Expert's device (Muninn)"]
    DB[("Memory tree<br/>SQLite: branches, records, salts")]
    SVC["kanit service<br/>1. prev = fingerprint(current record)<br/>2. new = fingerprint(changed record)<br/>3. sign with the expert key<br/>4. write to DB only if the chain accepts"]
    UI["Web UI<br/>Verify: DB vs chain"]
    ASK["Ask Muninn (ask.py)<br/>1. rank matching records<br/>2. verify each against the chain<br/>3. only verified ones go to the model"]
    LLM["Local model<br/>gemma4:e4b via Ollama"]
  end
  subgraph Solana["Solana"]
    P["muninn_ledger program"]
    ORG["Org PDA<br/>[org, admin]"]
    EXP["Expert PDA<br/>[expert, org, key]"]
    REC["RecordHead PDA<br/>[record, org, sha256(id)]"]
    EV["ChangeRecorded event<br/>(transaction log)"]
  end
  UI --> SVC --> DB
  SVC -- "record_change(record_id, action, prev_hash, new_hash)" --> P
  P --> ORG & EXP & REC & EV
  UI -- "read head + history" --> REC
  UI --> ASK --> DB
  ASK -- "verify: head_hash" --> REC
  ASK -- "trusted records only" --> LLM
```

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Threat model: [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) · Costs: [docs/COSTS.md](docs/COSTS.md)

### Repository layout

```
programs/muninn_ledger/        Anchor program (Rust) + LiteSVM tests
kanit/                         Python: Muninn memory tree + Solana client + demo web UI
  src/kanit/fingerprint.py     salted fingerprint, record id digest
  src/kanit/chain.py           instruction builders (solders), JSON-RPC, event decoding
  src/kanit/store.py           SQLite memory tree (subset of the Muninn-Core schema)
  src/kanit/service.py         chain first, then database; verify; history
  src/kanit/ask.py             Ask Muninn: rank, verify against the chain, local model (Ollama) answers
  src/kanit/web.py             FastAPI demo server
  src/kanit/static/            web UI: guided demo (index.html), full app (app.html), memory tree graph (graph.js),
                               shared style.css + common.js,
                               in-browser simulation (mock.js)
  tests/                       pytest: fingerprint unit tests + end-to-end on a local Solana
scripts/build-site.sh          builds the GitHub Pages live demo into site/
docs/                          architecture, threat model, costs
```

## The on-chain program

`programs/muninn_ledger` (Anchor 1.1.2):

| Instruction | Signer | What it does |
|---|---|---|
| `init_org(name_hash)` | admin | Creates the organization. Only a hash of its name goes on-chain. |
| `add_expert(key, role)` | admin | Binds an expert's key to the organization. |
| `revoke_expert()` | admin | Revokes an expert. The account stays, so past changes remain attributable. |
| `reinstate_expert()` | admin | Gives a revoked expert their authorization back (e.g. a contractor returns). |
| `record_change(record_id, action, prev_hash, new_hash)` | active expert | `prev_hash` must equal the record's current fingerprint. The version goes up and a `ChangeRecorded` event is emitted. |

The program rejects:

- `StaleHead`: writing on top of an old or tampered version.
- `ExpertInactive`: a change from a revoked expert.
- `AccountNotInitialized`: a key that is not registered, or that belongs to another organization.
- `ConstraintHasOne`: a non-admin adding experts.
- `FirstChangeMustBeCreate` and `AlreadyCreated`: a record that is not started with "create", or is created twice.
- `RecordErased`: a change to an erased record.
- `EraseMustClearFingerprint`: an erase that does not set the fingerprint to zero.
- `InvalidAction`: an unknown action.

## What is on-chain and what is not

| On-chain | Not on-chain |
|---|---|
| Record fingerprint (32 bytes) | Record text |
| Expert public key and signature | Expert and company names |
| Version, action, timestamp | Raw record IDs (only `sha256("muninn-record:" ‖ id)`) |

## Why Solana

- **A signature is an identity.** Every Solana transaction is an Ed25519 signature. The expert's own key *is* the proof of "who", with no separate signing infrastructure.
- **The rule is enforced by the network, not by us.** The `prev_hash == head` check runs inside the program. Neither Muninn nor the company's IT team can accept a change that skips a version.
- **Cheap enough to sign every change.** One change costs the base fee of 5,000 lamports (0.000005 SOL). The history lives in transaction logs (events), so it needs no extra rent. A record's head account is a one-time deposit of 1,473,200 lamports (measured with `getMinimumBalanceForRentExemption`). See [docs/COSTS.md](docs/COSTS.md).
- **Verifiable by outsiders.** An auditor or a customer can check a record against the chain without trusting Muninn.

## Is this already on Solana?

Hash notarization (writing a hash into a memo) proves that a hash existed at a time. The Solana Attestation Service lets an issuer attest a claim about a wallet. Neither keeps a version chain per record that only an authorized key can extend.

**The difference in one sentence:** Muninn Proof keeps an on-chain version chain per memory record that accepts a change only if it quotes the current fingerprint and is signed by a currently authorized expert, so a secretly edited database is both detected and blocked from being extended.

## Run it

Requirements: Solana CLI, Anchor 1.1.2, Surfpool, Rust, [uv](https://docs.astral.sh/uv/).

```bash
# 1. Program + tests
anchor build
cargo test -p muninn_ledger              # 11 LiteSVM tests

# 2. Local Solana (a fork of devnet) and deploy
surfpool start -n devnet --ci --no-deploy
solana program deploy target/deploy/muninn_ledger.so \
  --program-id target/deploy/muninn_ledger-keypair.json --url http://127.0.0.1:8899

# 3. Muninn side: tests, demo data, UI
cd kanit
uv run pytest                            # 10 tests (4 end-to-end against the local Solana)
uv run kanit setup                       # organization, experts, 13-record demo memory tree, all on-chain
uv run kanit seed                        # (optional) add any missing demo records
uv run kanit serve                       # http://127.0.0.1:8787 (guided demo), /app.html (full app)

# 4. (optional) the local model for Ask Muninn
ollama pull gemma4:e4b && ollama serve   # MUNINN_OLLAMA_URL / MUNINN_CHAT_MODEL to change
```

For devnet (about 1.1 SOL for the program, 0.15 SOL for the demo keys):

```bash
solana program deploy target/deploy/muninn_ledger.so \
  --program-id target/deploy/muninn_ledger-keypair.json --url devnet --with-compute-unit-price 50000
cd kanit
KANIT_HOME=~/.config/muninn-kanit-devnet uv run kanit setup --rpc https://api.devnet.solana.com
KANIT_HOME=~/.config/muninn-kanit-devnet uv run kanit serve
```

Expert keys are created outside the repo, in `$KANIT_HOME/keys/` (default `~/.config/muninn-kanit/keys/`).

Live demo build: `bash scripts/build-site.sh` writes `site/`; GitHub Actions publishes it to Pages on every push.

## What is simulated

- **The live demo page (GitHub Pages)** is an in-browser simulation (`kanit/src/kanit/static/mock.js`). There is no chain and no server behind it. It mirrors the program's change rules, signs with real Ed25519 (WebCrypto; browsers without Ed25519 fall back to a SHA-256 MAC), and computes the same SHA-256 fingerprints as the Python code (checked against `fingerprint.py`). The page says so in a banner. Next to each simulated signature, a link labelled "real one on devnet" opens a real transaction of the same kind (create, edit, approve, erase, revoke) that this program signed on devnet; the simulated signature itself is not on any chain.
- **Ask Muninn on the live page.** No model runs in the browser, so the simulated answer is the best verified record; the same ranking and the same chain check run as in `ask.py`. Locally, the answer is written by the local model.
- **Demo identities.** In the local demo, one server holds the keys of the admin and of three experts (Ayşe, Mehmet, Can), so a single screen can switch between them. Its admin actions are not authenticated; the server binds to 127.0.0.1 only. In a real deployment each expert's key stays on their own device.
- **Demo data.** "Bursa Kalıp A.Ş." and its records are fictional seed data.
- **Fees** are paid by each expert key. Fee sponsorship by the organization is on the roadmap.

## Built during the hackathon

All code in this repository was written during the Dev3pack hackathon, on 28 November 2026. It existed before only as an idea and as the product context:

- [Muninn](https://muninnhq.com) and its private core (`Muninn-Core`) existed before the hackathon. `kanit/src/kanit/store.py` re-implements a small subset of the Muninn-Core memory-tree schema (`nodes`, `decisions`) so the proof layer can be shown on its own. No Muninn-Core code is copied here.
- The logo files in `kanit/src/kanit/static/img/` come from the Muninn website.

## Status

| | |
|---|---|
| Program + 11 LiteSVM tests | done |
| Python service + 10 tests (4 end-to-end on a local Solana fork of devnet) | done |
| Ask Muninn: local model (gemma4:e4b via Ollama) answering only from chain-verified records | done |
| Web UI: self-playing guided demo (6 scenes, one click: 5 signed devnet transactions + 3 rejected attempts + one Ask Muninn answer, about a minute and a half) + full app with memory-tree graph, English/Turkish; live simulation on GitHub Pages | done |
| devnet deployment | done, 28 November 2026 (links at the top) |
| Demo video | done: https://youtu.be/sKH0o-nrT4g |

## Roadmap (next 3 months)

1. **Integrate into Muninn-Core** as a `kanit` module at its single write point (`Store._set`). This needs one change to Muninn's "no data leaves the device" rule: fingerprints only.
2. **Fee sponsorship:** the organization pays the fees, so experts never hold SOL.
3. **Pilot** with one manufacturer's quality team in Bursa.
4. **External verifier page:** an auditor pastes a record and its salt and checks it against the chain.
5. **Batch anchoring** for very large organizations: many changes sealed under one Merkle root (see [docs/COSTS.md](docs/COSTS.md)).

## Team

- **Ali Andaç Erdaş:** co-founder of Muninn, solo builder at this hackathon. GitHub [@aliandacerdass](https://github.com/aliandacerdass)

## License

MIT, see [LICENSE](LICENSE).
