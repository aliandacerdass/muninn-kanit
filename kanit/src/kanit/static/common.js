// Shared by the guided story (index.html) and the full app (app.html).
// API: the local server (kanit serve) or, on GitHub Pages, the in-browser simulation (mock.js).
const API = window.KANIT_MOCK || {
  get: async (p) => (await fetch(p)).json(),
  post: async (p, b) => (await fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) })).json(),
};
// ---- language: English (default) and Turkish; the choice is remembered in this browser ----
let LANG = (() => { try { return localStorage.getItem('muninn-lang') === 'tr' ? 'tr' : 'en'; } catch { return 'en'; } })();
const tx = (en, tr) => (LANG === 'tr' ? tr : en);
function setLang(l) {
  LANG = l; try { localStorage.setItem('muninn-lang', l); } catch {}
  document.documentElement.lang = l;
  document.querySelectorAll('.lang button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.l === l)));
  applyI18n(); if (window.onLang) window.onLang();
}
// Static text: <el data-i18n="key"> takes I18N[key] in the current language; data-i18n-ph sets a placeholder.
const I18N = {
  navDemo: ['Guided demo', 'Rehberli demo'], navApp: ['Full app', 'Tam uygulama'], loading: ['Loading…', 'Yükleniyor…'],
};
function applyI18n() {
  document.querySelectorAll('[data-i18n]').forEach((el) => { const v = I18N[el.dataset.i18n]; if (v) el.innerHTML = v[LANG === 'tr' ? 1 : 0]; });
  document.querySelectorAll('[data-i18n-ph]').forEach((el) => { const v = I18N[el.dataset.i18nPh]; if (v) el.placeholder = v[LANG === 'tr' ? 1 : 0]; });
}
function mountLang() {
  const el = document.querySelector('.lang'); if (!el) return;
  el.innerHTML = ['en', 'tr'].map((l) => `<button type="button" data-l="${l}" aria-pressed="${l === LANG}" aria-label="${l === 'en' ? 'English' : 'Türkçe'}">${l.toUpperCase()}</button>`).join('');
  el.onclick = (e) => { const b = e.target.closest('button'); if (b && b.dataset.l !== LANG) setLang(b.dataset.l); };
  document.documentElement.lang = LANG; applyI18n();
}

const NAMES = { ayse: ['Ayşe', 'Quality engineer', 'Kalite mühendisi'], mehmet: ['Mehmet', 'Quality lead', 'Kalite şefi'], can: ['Can', 'Maintenance contractor', 'Bakım yüklenicisi'] };
const role = (n) => (NAMES[n] ? NAMES[n][LANG === 'tr' ? 2 : 1] : '');
const statusLabel = (s) => tx({ candidate: 'Candidate', approved: 'Approved', rejected: 'Rejected', erased: 'Erased' }[s],
  { candidate: 'Aday', approved: 'Onaylı', rejected: 'Reddedildi', erased: 'Silindi' }[s]) || s;
const action = (a) => tx({ create: 'created', edit: 'edited', approve: 'approved', reject: 'rejected', move: 'moved', erase: 'erased (GDPR/KVKK)' }[a],
  { create: 'oluşturdu', edit: 'düzenledi', approve: 'onayladı', reject: 'reddetti', move: 'taşıdı', erase: 'sildi (KVKK)' }[a]) || a;
const msg = (code) => ({
  StaleHead: tx('Rejected on-chain (StaleHead): the record in the database does not match the signed version on-chain. No new version can be built on tampered data.',
    'Zincir reddetti (StaleHead): veritabanındaki kayıt zincirdeki imzalı sürümle eşleşmiyor. Değiştirilmiş verinin üstüne yeni sürüm kurulamaz.'),
  ExpertInactive: tx('Rejected on-chain (ExpertInactive): this expert\'s authorization was revoked by the organization.',
    'Zincir reddetti (ExpertInactive): bu uzmanın yetkisi kurum tarafından alındı.'),
  AccountNotInitialized: tx('Rejected on-chain: this key is not a registered expert of the organization.', 'Zincir reddetti: bu anahtar kurumun kayıtlı bir uzmanı değil.'),
  RecordErased: tx('Rejected on-chain (RecordErased): this record was erased on a GDPR/KVKK request and is frozen.',
    'Zincir reddetti (RecordErased): bu kayıt KVKK talebiyle silindi ve donduruldu.'),
}[code] || code);
const $ = (id) => document.getElementById(id);
const nm = (n) => (NAMES[n] || [n])[0];
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const locale = () => (LANG === 'tr' ? 'tr-TR' : 'en-GB');
const time = (ts) => new Date(ts * 1000).toLocaleString(locale(), { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' });
const clock = () => new Date().toLocaleTimeString(locale(), { hour: '2-digit', minute: '2-digit', second: '2-digit' });
const short = (h, n = 10) => (h ? h.slice(0, n) + '…' : '–');
// In the simulation the signature is not on any chain; the link opens a real devnet transaction of the same kind.
const proofLink = (explorer, sig, label) => window.KANIT_MOCK
  ? `<span class="mono" title="${sig}">${tx('sig', 'imza')} ${short(sig, 10)} (${tx('simulated', 'simülasyon')})</span>${explorer ? ` · <a class="txlink" href="${explorer}" target="_blank" rel="noopener" title="${tx('A real transaction of the same kind, signed by this program on Solana devnet', 'Bu programın Solana devnet’te imzaladığı aynı türden gerçek bir işlem')}">${tx('real one on devnet ↗', 'devnet’te gerçeği ↗')}</a>` : ''}`
  : explorer ? `<a class="txlink" href="${explorer}" target="_blank" rel="noopener">${label || tx('view transaction ↗', 'işlemi gör ↗')}</a>`
  : `<span class="mono" title="${sig}">${tx('sig', 'imza')} ${short(sig, 10)}</span>`;
const chip = (p) => ({
  ok: `<span class="chip chip--ok">${tx('Matches chain', 'Zincirle eşleşiyor')} · v${p.version}</span>`,
  tampered: `<span class="chip chip--bad">${tx('Tampered', 'Değiştirilmiş')}</span>`,
  erased: `<span class="chip chip--mute">${tx('Erased', 'Silindi')} · v${p.version}</span>`,
  unanchored: `<span class="chip chip--bad">${tx('Not on-chain', 'Zincirde yok')}</span>`,
}[p.status] || '');
const netLabel = (c) => ({ devnet: tx('Solana devnet · live', 'Solana devnet · canlı'), local: tx('Local Solana', 'Yerel Solana'), mock: tx('Simulation · in your browser', 'Simülasyon · tarayıcında') }[c] || c);

// ---- dotted light art (canvas): draw a white shape, sample it, render square dots with a gold light ----
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
function dither(cv, draw, { step = 6, box = [0.2, 0.37, 0.6, 0.47] } = {}) {
  // the shape fills `box` (x, y, w, h as fractions), leaving room for the poster's text above and below
  const N = 160, off = document.createElement('canvas'); off.width = off.height = N;
  const o = off.getContext('2d', { willReadFrequently: true });
  o.fillStyle = '#000'; o.fillRect(0, 0, N, N); o.fillStyle = o.strokeStyle = '#fff'; o.lineCap = 'round'; o.lineJoin = 'round';
  draw(o, N);
  const px = o.getImageData(0, 0, N, N).data;
  const dpr = Math.min(2, devicePixelRatio || 1), W = cv.clientWidth || 320, H = cv.clientHeight || W;
  cv.width = W * dpr; cv.height = H * dpr;
  const c = cv.getContext('2d'); c.scale(dpr, dpr);
  const [bx, by, bw, bh] = box, lx = W * (bx + bw / 2), ly = H * (by + bh / 2), R = Math.min(W, H);
  const pts = [];
  for (let y = step / 2; y < H; y += step) for (let x = step / 2; x < W; x += step) {
    const fx = (x / W - bx) / bw, fy = (y / H - by) / bh, inside = fx >= 0 && fx < 1 && fy >= 0 && fy < 1;
    const v = inside ? px[(Math.floor(fy * N) * N + Math.floor(fx * N)) * 4] / 255 : 0;
    if (v > 0.1) pts.push([x, y, v, Math.random(), Math.hypot(x - lx, y - ly) / R]);
    else if (Math.random() < 0.012) pts.push([x, y, 0.35, Math.random(), 1]); // stars
  }
  function frame(t) {
    if (!cv.isConnected) return;
    c.clearRect(0, 0, W, H);
    const g = c.createRadialGradient(lx, ly, 0, lx, ly, R * 0.55);
    g.addColorStop(0, 'rgba(242,182,50,.30)'); g.addColorStop(0.45, 'rgba(242,182,50,.08)'); g.addColorStop(1, 'rgba(242,182,50,0)');
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    for (const [x, y, v, r, d] of pts) {
      const tw = REDUCED ? 1 : 0.7 + 0.3 * Math.sin(t / 650 + r * 6.283);
      c.globalAlpha = Math.min(1, v * tw);
      c.fillStyle = d < 0.22 ? '#FFE3A1' : d < 0.34 ? '#F7DDA0' : '#F4F2EC';
      const s = Math.max(1, step * 0.62 * v);
      c.fillRect(x - s / 2, y - s / 2, s, s);
    }
    c.globalAlpha = 1;
    if (!REDUCED) requestAnimationFrame(frame);
  }
  frame(0);
}

const ART = {
  doc: (o, N) => {
    o.lineWidth = 6; o.strokeRect(N * 0.28, N * 0.2, N * 0.44, N * 0.6);
    o.lineWidth = 4; for (let i = 0; i < 3; i++) { o.beginPath(); o.moveTo(N * 0.36, N * (0.32 + i * 0.08)); o.lineTo(N * 0.64, N * (0.32 + i * 0.08)); o.stroke(); }
    o.font = `900 ${N * 0.3}px Nunito, sans-serif`; o.textAlign = 'center'; o.fillText('?', N * 0.5, N * 0.76);
  },
  fingerprint: (o, N) => {
    o.lineWidth = 4;
    for (let i = 1; i <= 6; i++) { o.beginPath(); o.ellipse(N / 2, N / 2, i * N * 0.07, i * N * 0.082, 0, -Math.PI / 2 + 0.5 + i * 0.06, Math.PI * 1.5 - 0.5 + i * 0.04); o.stroke(); }
  },
  chain: (o, N) => {
    o.lineWidth = 7;
    for (let i = 0; i < 3; i++) { const x = N * (0.14 + i * 0.25); o.beginPath(); o.roundRect(x, N * 0.4, N * 0.22, N * 0.2, 12); o.stroke(); }
    o.lineWidth = 4; for (let i = 0; i < 2; i++) { const x = N * (0.36 + i * 0.25); o.beginPath(); o.moveTo(x, N * 0.5); o.lineTo(x + N * 0.03, N * 0.5); o.stroke(); }
  },
  key: (o, N) => {
    o.lineWidth = 7; o.beginPath(); o.arc(N * 0.34, N * 0.5, N * 0.11, 0, 7); o.stroke();
    o.beginPath(); o.moveTo(N * 0.45, N * 0.5); o.lineTo(N * 0.8, N * 0.5); o.moveTo(N * 0.7, N * 0.5); o.lineTo(N * 0.7, N * 0.6); o.moveTo(N * 0.78, N * 0.5); o.lineTo(N * 0.78, N * 0.58); o.stroke();
    o.lineWidth = 6; o.beginPath(); o.moveTo(N * 0.2, N * 0.78); o.lineTo(N * 0.82, N * 0.22); o.stroke();
  },
  crack: (o, N) => {
    o.beginPath(); o.roundRect(N * 0.26, N * 0.26, N * 0.48, N * 0.48, 14); o.fill();
    o.strokeStyle = '#000'; o.lineWidth = 6; o.beginPath();
    o.moveTo(N * 0.52, N * 0.2); o.lineTo(N * 0.46, N * 0.38); o.lineTo(N * 0.56, N * 0.5); o.lineTo(N * 0.45, N * 0.64); o.lineTo(N * 0.5, N * 0.8); o.stroke();
  },
  fade: (o, N) => {
    const g = o.createLinearGradient(N * 0.2, 0, N * 0.85, 0); g.addColorStop(0, '#fff'); g.addColorStop(1, '#000');
    o.fillStyle = g; o.beginPath(); o.arc(N / 2, N / 2, N * 0.3, 0, 7); o.fill();
  },
  network: (o, N) => {
    const p = [[0.5, 0.28], [0.26, 0.5], [0.74, 0.5], [0.36, 0.74], [0.64, 0.74]].map(([x, y]) => [x * N, y * N]);
    o.lineWidth = 3; o.beginPath(); for (const a of p) for (const b of p) { o.moveTo(...a); o.lineTo(...b); } o.stroke();
    for (const [x, y] of p) { o.beginPath(); o.arc(x, y, N * 0.06, 0, 7); o.fill(); }
  },
};
// Paint a canvas with one of the ART shapes, or the Muninn raven (from the logo file).
async function paint(cv, art) {
  if (ART[art]) return dither(cv, ART[art]);
  const img = await new Promise((res) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => res(null); i.src = 'static/img/kuzgun-beyaz.png'; });
  dither(cv, (o, N) => {
    if (!img) { o.beginPath(); o.arc(N / 2, N / 2, N * 0.3, 0, 7); o.fill(); return; }
    const w = N * 0.74, h = (img.height / img.width) * w; o.drawImage(img, (N - w) / 2, N * 0.52 - h / 2, w, h);
  });
}

// ---- Ask Muninn: the answer, its signed sources, and the records that were left out ----
function askHTML(r) {
  const model = r.model ? `${r.model} · ${tx('local model, on this machine', 'yerel model, bu makinede')}`
    : window.KANIT_MOCK ? tx('simulation · no model in the browser', 'simülasyon · tarayıcıda model yok') : tx('no model running · best verified record', 'model çalışmıyor · en iyi doğrulanmış kayıt');
  const answer = r.answer ? esc(r.answer).replace(/\[(\d+)\]/g, '<sup class="cite">[$1]</sup>') : tx('No signed record answers this question.', 'Bu soruyu cevaplayan imzalı bir kayıt yok.');
  const src = r.sources.map((x, i) => `<li><span class="ask__n">[${i + 1}]</span><div><div>${esc(x.text)}</div><div class="note">${esc(x.path)} · v${x.version} · ${tx('signed by', 'imzalayan')} ${nm(x.last_expert)}${x.record_explorer ? ` · <a class="txlink" href="${x.record_explorer}" target="_blank" rel="noopener">${tx('on-chain record ↗', 'zincirdeki kayıt ↗')}</a>` : ''}</div></div></li>`).join('');
  const ex = r.excluded.map((x) => `<li><span class="ask__n">✗</span><div><div>${esc(x.text)}</div><div class="note">${esc(x.path)} · ${x.status === 'tampered' ? tx('database text ≠ signed version', 'veritabanındaki metin ≠ imzalı sürüm') : tx('not on-chain', 'zincirde yok')}</div></div></li>`).join('');
  return `<div class="ask__a"><div class="ask__model">${model}</div><p class="ask__text">${answer}</p></div>
    ${src ? `<div class="ask__h">${tx('Sources · expert-signed, matching the chain', 'Kaynaklar · uzman imzalı, zincirle eşleşiyor')}</div><ol class="ask__src">${src}</ol>` : ''}
    ${ex ? `<div class="ask__h ask__h--bad">${tx('Left out · the chain no longer confirms these', 'Dışarıda bırakıldı · zincir bunları artık doğrulamıyor')}</div><ol class="ask__src ask__src--bad">${ex}</ol>` : ''}
    ${window.KANIT_MOCK ? `<p class="note">${tx('Simulation: no model runs in the browser, so the answer is the best verified record. Locally, Muninn’s own model (gemma4:e4b via Ollama) writes the answer from the same verified records.', 'Simülasyon: tarayıcıda model çalışmıyor; cevap en iyi doğrulanmış kayıt. Yerelde Muninn’in kendi modeli (Ollama ile gemma4:e4b) aynı doğrulanmış kayıtlardan cevap yazar.')}</p>` : ''}`;
}
