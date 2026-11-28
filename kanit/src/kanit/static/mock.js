// Muninn Proof · in-browser simulation (powers the GitHub Pages live demo).
//
// SIMULATED: there is no chain and no server here. It mirrors the change rules of
// programs/muninn_ledger: active expert, prev_hash == head, first change must be
// "create", an erase must clear the fingerprint, an erased record is frozen. Signatures are
// real Ed25519 (WebCrypto; older browsers fall back to a SHA-256 MAC) and
// fingerprints match kanit/fingerprint.py byte for byte: sha256(salt ‖ canonical_json{id,node_id,status,text}).
// State lives in this browser's localStorage.
(() => {
  const STORE = 'muninn-kanit-mock-v3';
  // Simulated signatures are not on any chain. Each one links to a REAL transaction of the same kind that this
  // program signed on Solana devnet, so a visitor can open one on Explorer (the UI labels it as an example).
  const DEVNET = 'https://explorer.solana.com';
  const EXAMPLE = {
    create: '3ERKJCxM1JQVmQ1m6PvisRJNtHtNsSUcf3kkEjRh4ZGx3VMRBJVhmfFeTt4pRqdMYZzobhGvgR9wp3EvaokDZk72',
    edit: '4R7vUAtRgzDcerJBSbQBbWq7ebQmfhbMthMgwq83bj2U1ihWdQdcAd9e5q3K5Lx884nEyT9WxsxEfPWD8yPedXtJ',
    approve: '2ZQ94ZPijQYAZerrLnCTirZyxYZfW2d3JGgD27f1bX3yJTChn8uGq47MA2FguKv7NhbnEQpHQ4RAWNBtiTswqRsz',
    erase: '4Ym4VMKyNb2Wzir7BJchcCijSZSSipYSLxupqDR4KH9kRUUJEkvrznVC7H7myS6Dm7x5quLnPMoR9PfE5iwHbeVi',
    revoke: '5Ts3MPjUt5p6QXh783Z8CYQaurdAgJXaboB3YLcrunxXbzsMxQP8A91xLwaoD4jmdpvhU2nBfGqw66punFifriWH',
    reinstate: '5AuXMB1TJdUVk1WuF9MR2dfVoWLJkNC1sYzW1GMVothF5MGNhySoGtpc8uJH9dFDhVwVCwPHphydzbVmhPkfqmCN',
  };
  const example = (a) => (EXAMPLE[a] ? `${DEVNET}/tx/${EXAMPLE[a]}?cluster=devnet` : null);
  const PROGRAM_ON_DEVNET = `${DEVNET}/address/HCRdCRKZBpKG6h47w4UTAaj6hZEJtVtm4q3kbNaA6qo5?cluster=devnet`;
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

  // ---- demo data (same as SEED in kanit/__init__.py) ----
  const SEED = [
    ['Quality', 'Mold K-12', 'ayse', 'Mold K-12 cycle time is 42 s. Above 45 s the risk of flash rises.', 'mehmet'],
    ['Quality', 'Mold K-12', 'ayse', 'Mold K-12 temperature is kept between 180 and 190 °C.', null],
    ['Quality', 'Mold K-12', 'mehmet', 'Mold K-12 cooling time never goes below 8 s.', 'ayse'],
    ['Quality', 'Hardness testing', 'mehmet', 'Rockwell hardness: take 3 readings per sample and report the average.', 'ayse'],
    ['Quality', 'Hardness testing', 'ayse', 'Hardness target for part B-7 is 58 to 62 HRC.', 'mehmet'],
    ['Quality', 'Visual inspection', 'ayse', 'Flash longer than 0.3 mm on the parting line is a reject.', 'mehmet'],
    ['Quality', 'Visual inspection', 'mehmet', 'Check the first 5 parts of every shift under the inspection lamp.', null],
    ['Production', 'Shift handover', 'mehmet', 'At shift handover, open nonconformities are handed over in the system, not verbally.', null],
    ['Production', 'Shift handover', 'ayse', 'Scrap counts are entered before the shift ends.', 'mehmet'],
    ['Production', 'Press P-3', 'ayse', 'Press P-3 holding pressure is 650 bar for PA66 parts.', 'mehmet'],
    ['Materials', 'Raw material', 'mehmet', 'Dry PA66 granules at 80 °C for 4 hours before use.', 'ayse'],
    ['Materials', 'Raw material', 'ayse', 'Recycled material share stays below 20%.', null],
    ['Maintenance', 'Preventive maintenance', 'mehmet', 'Mold K-12 ejector pins are checked every 50,000 cycles.', 'ayse'],
  ];
  async function seed() {
    W = { org: { name: 'Bursa Kalıp A.Ş.' }, admin: await newKey(), experts: {}, nodes: [], decisions: [], salts: {}, heads: {}, events: [] };
    for (const n of ['ayse', 'mehmet', 'can']) W.experts[n] = { key: await newKey(), active: true, changes: 0, added_at: now() };
    const node = (title, kind, parent) => {
      const found = W.nodes.find((n) => n.title === title && n.parent_id === (parent?.id || null)); if (found) return found;
      const n = { id: uuid(), parent_id: parent?.id || null, title, kind, created_at: new Date().toISOString() }; W.nodes.push(n); return n;
    };
    const root = node('Bursa Kalıp A.Ş.', 'root');
    for (const [area, topic, author, text, approver] of SEED) {
      const t = node(topic, 'topic', node(area, 'area', root));
      const { d } = await create(author, t.id, text);
      if (approver) await change(approver, d.id, 'approve');
    }
    save();
  }

  // ---- Ask Muninn (same ranking as kanit/ask.py; no model in the browser: the answer is the best verified record) ----
  const STOP = new Set(('the and for are was were what who whom how which with that this does from into has have when where why can ' +
    'should must our your their its about there bir için nedir kaç ile olan gibi daha çok nasıl hangi neden niye kim nerede zaman olarak olmalı gerekir').split(' '));
  const words = (t) => new Set((t.toLowerCase().match(/[\p{L}\p{N}_]+/gu) || []).filter((w) => (w.length >= 3 || /^\d+$/.test(w)) && !STOP.has(w)));
  const overlap = (a, b) => [...a].filter((w) => b.has(w)).length;
  function pathOf(nid) { const parts = []; let n = W.nodes.find((x) => x.id === nid); while (n && n.parent_id) { parts.unshift(n.title); n = W.nodes.find((x) => x.id === n.parent_id); } return parts.join(' › '); }
  const strong = (list) => { const best = Math.max(0, ...list.map((x) => x.score)); return list.filter((x) => x.score * 2 >= best).slice(0, 5); };
  async function askMock(question) {
    const q = words(question), scored = [];
    for (const d of W.decisions) {
      if (d.status === 'erased' || !d.text) continue;
      const path = pathOf(d.node_id), score = overlap(q, words(d.text)) * 2 + overlap(q, words(path));
      if (score) scored.push({ d, path, score });
    }
    scored.sort((a, b) => b.score - a.score || (b.d.updated_at > a.d.updated_at ? 1 : -1));
    const trusted = [], excluded = [];
    for (const x of scored.slice(0, 8)) { const v = await verify(x.d); (v.status === 'ok' ? trusted : excluded).push({ ...x, v }); }
    const src = strong(trusted), ex = strong(excluded);
    return {
      answer: src[0] ? src[0].d.text : '', model: null,
      sources: src.map((x) => ({ id: x.d.id, text: x.d.text, path: x.path, version: x.v.version, last_expert: x.v.last_expert, updated_at: x.v.updated_at, record_explorer: null })),
      excluded: ex.map((x) => ({ id: x.d.id, text: x.d.text, path: x.path, status: x.v.status })),
    };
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
          program_explorer: PROGRAM_ON_DEVNET,
          experts: Object.entries(W.experts).map(([name, e]) => ({ name, key: e.key.pub, active: e.active, changes: e.changes, explorer: null })),
          nodes: W.nodes,
          decisions: await Promise.all(W.decisions.filter((d) => !ids || ids.includes(d.id)).map(async (d) => ({ ...d, proof: await verify(d) }))),
        };
      }
      const m = path.match(/^\/api\/decisions\/([^/]+)\/history$/);
      if (m) {
        const rid = await recordId(m[1]);
        return W.events.filter((e) => e.rid === rid).map((e) => ({ ...e, expert_name: nameOf(e.expert), explorer: example(e.action) }));
      }
      return { ok: false, code: 'Unknown path' };
    },
    async post(path, b = {}) {
      if (!W) { load(); if (!W) await seed(); }
      if (path === '/api/ask') return askMock(String(b.question || ''));
      if (path === '/api/decisions') return guard(async () => { const { sig, d } = await create(b.expert, b.node_id, b.text.trim()); return ok(sig, { decision: { ...d }, explorer: example('create') }); });
      let m = path.match(/^\/api\/experts\/([^/]+)\/revoke$/);
      if (m) return guard(async () => { // muninn_ledger::revoke_expert: signed by the admin
        const e = W.experts[m[1]]; e.active = false; e.revoked_at = now();
        return ok(b58(await sign(W.admin, enc.encode(`revoke:${e.key.pub}:${e.revoked_at}`))), { explorer: example('revoke') });
      });
      m = path.match(/^\/api\/experts\/([^/]+)\/reinstate$/);
      if (m) return guard(async () => { // muninn_ledger::reinstate_expert: signed by the admin
        const e = W.experts[m[1]]; e.active = true;
        return ok(b58(await sign(W.admin, enc.encode(`reinstate:${e.key.pub}:${now()}`))), { explorer: example('reinstate') });
      });
      m = path.match(/^\/api\/decisions\/([^/]+)\/(\w+)$/);
      if (!m) return { ok: false, code: 'Unknown path' };
      const [, id, action] = m;
      if (action === 'tamper') return guard(async () => { getD(id).text = b.text; return { ok: true }; });
      if (action === 'erase') return guard(async () => ok(await erase(b.expert, id), { explorer: example('erase') }));
      const fields = action === 'edit' && b.text ? { text: b.text.trim() } : action === 'move' && b.node_id ? { node_id: b.node_id } : {};
      return guard(async () => ok(await change(b.expert, id, action, fields), { explorer: example(action) }));
    },
  };
})();
