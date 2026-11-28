// Muninn Proof · in-browser simulation (powers the GitHub Pages live demo).
//
// SIMULATED: there is no chain and no server here. It mirrors the change rules of
// programs/muninn_ledger: active expert, prev_hash == head, first change must be
// "create", an erase must clear the fingerprint, an erased record is frozen. Signatures are
// real Ed25519 (WebCrypto; older browsers fall back to a SHA-256 MAC) and
// fingerprints match kanit/fingerprint.py byte for byte: sha256(salt ‖ canonical_json{id,node_id,status,text}).
// State lives in this browser's localStorage.
(() => {
  const STORE = 'muninn-kanit-mock-v2';
  const REPO = 'https://github.com/aliandacerdass/muninn-kanit';
  const ACTIONS = ['create', 'edit', 'approve', 'reject', 'move', 'erase'];
  const STATUS_FOR = { approve: 'approved', reject: 'rejected' };
  const ZERO = '00'.repeat(32);
  const enc = new TextEncoder();

  const hex = (b) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, '0')).join('');
  const unhex = (h) => new Uint8Array(h.match(/../g).map((x) => parseInt(x, 16)));
  const cat = (...parts) => { const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0)); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out; };
  const sha = async (bytes) => new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  const now = () => Math.floor(Date.now() / 1000);
  const uuid = () => crypto.randomUUID();
  const B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';
  function b58(bytes) {
    let n = BigInt('0x' + (hex(bytes) || '0')), s = '';
    while (n > 0n) { s = B58[Number(n % 58n)] + s; n /= 58n; }
    for (const b of bytes) { if (b) break; s = '1' + s; }
    return s;
  }

  // ---- keys and signatures ----
  async function newKey() {
    try {
      const k = await crypto.subtle.generateKey({ name: 'Ed25519' }, true, ['sign', 'verify']);
      return { alg: 'Ed25519', pub: b58(new Uint8Array(await crypto.subtle.exportKey('raw', k.publicKey))), jwk: await crypto.subtle.exportKey('jwk', k.privateKey) };
    } catch { // older browsers without Ed25519
      const secret = crypto.getRandomValues(new Uint8Array(32));
      return { alg: 'sha256-mac', pub: b58(await sha(secret)), secret: hex(secret) };
    }
  }
  async function sign(key, msg) {
    if (key.alg === 'Ed25519') {
      const k = await crypto.subtle.importKey('jwk', key.jwk, { name: 'Ed25519' }, false, ['sign']);
      return new Uint8Array(await crypto.subtle.sign('Ed25519', k, msg));
    }
    const a = await sha(cat(unhex(key.secret), msg)); return cat(a, await sha(a));
  }

  // ---- fingerprint (same as fingerprint.py) ----
  const canonical = (d) => enc.encode(JSON.stringify({ id: d.id, node_id: d.node_id, status: d.status, text: d.text }));
  const fingerprint = async (d, saltHex) => hex(await sha(cat(unhex(saltHex), canonical(d))));
  const recordId = async (id) => hex(await sha(enc.encode('muninn-record:' + id)));

  // ---- state ----
  let W = null;
  const save = () => localStorage.setItem(STORE, JSON.stringify(W));
  function load() { try { W = JSON.parse(localStorage.getItem(STORE)); } catch { W = null; } }

  class ChainError extends Error { constructor(code) { super(code); this.code = code; } }

  // muninn_ledger::record_change
  async function recordChange(name, did, action, prev, next) {
    const e = W.experts[name];
    if (!e) throw new ChainError('AccountNotInitialized');
    if (!e.active) throw new ChainError('ExpertInactive');
    const a = ACTIONS.indexOf(action);
    if (action === 'erase' && next !== ZERO) throw new ChainError('EraseMustClearFingerprint');
    const rid = await recordId(did);
    const h = W.heads[rid];
    if (!h) {
      if (action !== 'create' || prev !== ZERO) throw new ChainError('FirstChangeMustBeCreate');
    } else {
      if (action === 'create') throw new ChainError('AlreadyCreated');
      if (h.last_action === 'erase') throw new ChainError('RecordErased');
      if (prev !== h.head) throw new ChainError('StaleHead');
    }
    const ts = now();
    const msg = cat(unhex(rid), new Uint8Array([a]), unhex(prev), unhex(next), enc.encode(String(ts)));
    const sig = b58(await sign(e.key, msg));
    const version = (h?.version || 0) + 1;
    W.heads[rid] = { version, head: next, last_action: action, last_expert: e.key.pub, updated_at: ts };
    W.events.push({ rid, version, action, prev, new: next, expert: e.key.pub, ts, sig });
    e.changes += 1;
    return sig;
  }

  const getD = (id) => { const d = W.decisions.find((x) => x.id === id); if (!d) throw new ChainError('Record not found'); return d; };
  const fp = async (d) => (W.salts[d.id] ? fingerprint(d, W.salts[d.id]) : ZERO);
  const nameOf = (pub) => Object.keys(W.experts).find((n) => W.experts[n].key.pub === pub) || pub.slice(0, 4) + '…';

  async function create(expert, nodeId, text) {
    const d = { id: uuid(), node_id: nodeId, text, status: 'candidate', created_at: new Date().toISOString(), updated_at: new Date().toISOString() };
    W.salts[d.id] = hex(crypto.getRandomValues(new Uint8Array(32)));
    try { const sig = await recordChange(expert, d.id, 'create', ZERO, await fp(d)); W.decisions.push(d); return { sig, d }; }
    catch (e) { delete W.salts[d.id]; throw e; }
  }
  async function change(expert, id, action, fields = {}) {
    const cur = getD(id);
    if (STATUS_FOR[action]) fields.status = STATUS_FOR[action];
    const next = { ...cur, ...fields };
    const sig = await recordChange(expert, id, action, await fp(cur), await fp(next));
    Object.assign(cur, fields, { updated_at: new Date().toISOString() });
    return sig;
  }
  async function erase(expert, id) {
    const cur = getD(id);
    const sig = await recordChange(expert, id, 'erase', await fp(cur), ZERO);
    delete W.salts[id]; Object.assign(cur, { text: '', status: 'erased' });
    return sig;
  }
  async function verify(d) {
    const h = W.heads[await recordId(d.id)];
    if (!h) return { status: 'unanchored' };
    const base = { version: h.version, last_expert: nameOf(h.last_expert), updated_at: h.updated_at, chain_hash: h.head };
    if (h.last_action === 'erase') return { ...base, status: 'erased' };
    const local = await fp(d);
    return { ...base, status: local === h.head ? 'ok' : 'tampered', local_hash: local };
  }

  // ---- demo data (same as the seed in kanit/__init__.py) ----
  async function seed() {
    W = { org: { name: 'Bursa Kalıp A.Ş.' }, admin: await newKey(), experts: {}, nodes: [], decisions: [], salts: {}, heads: {}, events: [] };
    for (const n of ['ayse', 'mehmet', 'can']) W.experts[n] = { key: await newKey(), active: true, changes: 0, added_at: now() };
    const node = (title, kind, parent) => { const n = { id: uuid(), parent_id: parent?.id || null, title, kind, created_at: new Date().toISOString() }; W.nodes.push(n); return n; };
    const root = node('Bursa Kalıp A.Ş.', 'root');
    const kalite = node('Quality', 'area', root), uretim = node('Production', 'area', root);
    const k12 = node('Mold K-12', 'topic', kalite), sertlik = node('Hardness testing', 'topic', kalite), vardiya = node('Shift handover', 'topic', uretim);
    const last = () => W.decisions.at(-1).id;
    await create('ayse', k12.id, "Mold K-12 cycle time is 42 s. Above 45 s the risk of flash rises."); await change('mehmet', last(), 'approve');
    await create('ayse', k12.id, 'Mold K-12 temperature is kept between 180 and 190 °C.');
    await create('mehmet', sertlik.id, 'Rockwell hardness: take 3 readings per sample and report the average.'); await change('ayse', last(), 'approve');
    await create('mehmet', vardiya.id, 'At shift handover, open nonconformities are handed over in the system, not verbally.');
    save();
  }

  // ---- same API as web.py ----
  const ok = (sig, extra = {}) => ({ ok: true, sig, explorer: null, ...extra });
  async function guard(fn) { try { const r = await fn(); save(); return r; } catch (e) { return { ok: false, code: e.code || e.message }; } }

  window.KANIT_MOCK = {
    async reset() { localStorage.removeItem(STORE); await seed(); },
    async get(path) {
      if (!W) { load(); if (!W) await seed(); }
      const [base, qs] = path.split('?');
      const ids = qs && qs.startsWith('ids=') ? qs.slice(4).split(',').filter(Boolean) : null;
      if (base === '/api/state') {
        return {
          org_name: W.org.name, cluster: 'mock', org: null, org_explorer: null,
          program_explorer: `${REPO}/tree/main/programs/muninn_ledger`,
          experts: Object.entries(W.experts).map(([name, e]) => ({ name, key: e.key.pub, active: e.active, changes: e.changes, explorer: null })),
          nodes: W.nodes,
          decisions: await Promise.all(W.decisions.filter((d) => !ids || ids.includes(d.id)).map(async (d) => ({ ...d, proof: await verify(d) }))),
        };
      }
      const m = path.match(/^\/api\/decisions\/([^/]+)\/history$/);
      if (m) {
        const rid = await recordId(m[1]);
        return W.events.filter((e) => e.rid === rid).map((e) => ({ ...e, expert_name: nameOf(e.expert), explorer: null }));
      }
      return { ok: false, code: 'Unknown path' };
    },
    async post(path, b = {}) {
      if (!W) { load(); if (!W) await seed(); }
      if (path === '/api/decisions') return guard(async () => { const { sig, d } = await create(b.expert, b.node_id, b.text.trim()); return ok(sig, { decision: { ...d } }); });
      let m = path.match(/^\/api\/experts\/([^/]+)\/revoke$/);
      if (m) return guard(async () => { // muninn_ledger::revoke_expert: signed by the admin
        const e = W.experts[m[1]]; e.active = false; e.revoked_at = now();
        return ok(b58(await sign(W.admin, enc.encode(`revoke:${e.key.pub}:${e.revoked_at}`))));
      });
      m = path.match(/^\/api\/decisions\/([^/]+)\/(\w+)$/);
      if (!m) return { ok: false, code: 'Unknown path' };
      const [, id, action] = m;
      if (action === 'tamper') return guard(async () => { getD(id).text = b.text; return { ok: true }; });
      if (action === 'erase') return guard(async () => ok(await erase(b.expert, id)));
      const fields = action === 'edit' && b.text ? { text: b.text.trim() } : action === 'move' && b.node_id ? { node_id: b.node_id } : {};
      return guard(async () => ok(await change(b.expert, id, action, fields)));
    },
  };
})();
