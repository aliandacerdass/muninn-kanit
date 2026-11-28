# Architecture

## Components

| Component | Location | Role |
|---|---|---|
| `muninn_ledger` | `programs/muninn_ledger/` (Anchor, Rust) | Organization, expert and record-head accounts; the change rules. |
| `fingerprint.py` | `kanit/src/kanit/` | `sha256(salt ‖ canonical{id, node_id, status, text})`, record id digest. |
| `chain.py` | `kanit/src/kanit/` | Builds and signs transactions with `solders`, JSON-RPC calls, event decoding. |
| `store.py` | `kanit/src/kanit/` | Subset of the Muninn-Core schema: `nodes`, `decisions`, plus `kanit_salts`. |
| `service.py` | `kanit/src/kanit/` | Writes each change to the chain first, then to the database. Verification and history. |
| `web.py` + `static/index.html` | `kanit/src/kanit/` | Demo UI (FastAPI, bound to 127.0.0.1). |
| `static/mock.js` | `kanit/src/kanit/` | In-browser simulation used by the GitHub Pages live demo. |

## The path of one change

1. An expert edits a record in the UI.
2. The service computes the fingerprint of the record **as it is now in the database** (`prev`) and of the changed record (`new`).
3. It sends `record_change(sha256(id), action, prev, new)`, signed with the expert's key.
4. The program checks:
   - The signer is a registered, active expert of this organization.
   - `prev` equals the record's on-chain `head_hash`.
5. If both hold, the version goes up and a `ChangeRecorded` event is written. **Only then** is the database updated.
6. If the chain rejects the change, the database is not touched.

## Verification

`verify(id)` recomputes the local fingerprint and compares it with `RecordHead.head_hash`:

| Result | Meaning |
|---|---|
| `ok` | Identical. Version, signer and time are shown. |
| `tampered` | The database was changed without a signed change. |
| `erased` | Erased under GDPR/KVKK. |
| `unanchored` | The record is not on-chain at all. |

`history(id)` finds the transactions that touched the record account (`getSignaturesForAddress`) and decodes the `ChangeRecorded` event in each log. The result lists who moved the record from which fingerprint to which, and when.

## Why "chain first, then database"

The other order would let a change the chain rejected stay in the database. With this order, every approved content in the database has a signed counterpart on-chain. If it does not, that is tampering.

## Relation to Muninn-Core

`store.py` is a subset of the tables in Muninn-Core's `motor/src/muninn/db.py`. In Muninn-Core, too, every record write goes through one place (`Store._set`). Integration means calling `kanit` at that point.
