// Memory tree as a live graph (Obsidian-style): organization -> areas -> topics -> records.
// A small canvas force layout, no library. Records are coloured by their on-chain proof.
(() => {
  const C = { cream: '#F4F2EC', gold: '#F2B632', bad: '#FF6B5B', dim: 'rgba(244,242,236,.38)', line: 'rgba(244,242,236,.14)', hi: 'rgba(242,182,50,.8)' };
  const SIZE = { root: 11, area: 7.5, topic: 5.5, project: 5.5, record: 3.8 };
  const WEIGHT = { root: 2.2, area: 1.5, topic: 1.15, project: 1.15, record: 0.65 };
  const REST = { area: 125, topic: 88, project: 88, record: 44 };

  class MemoryGraph {
    constructor(canvas, { onSelect = () => {}, label = (n) => n.id } = {}) {
      this.cv = canvas; this.ctx = canvas.getContext('2d'); this.onSelect = onSelect; this.label = label;
      this.nodes = []; this.links = []; this.byId = new Map(); this.hover = null; this.selected = null; this.drag = null;
      this.alpha = 1; this.W = 0; this.H = 0; this.stars = [];
      this.reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
      new ResizeObserver(() => this.resize()).observe(canvas);
      this.resize(); this.bind();
      this.frame = this.frame.bind(this); requestAnimationFrame(this.frame);
    }

    resize() {
      const r = this.cv.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1);
      if (!r.width || !r.height) return;
      const first = !this.W; this.W = r.width; this.H = r.height;
      this.cv.width = r.width * dpr; this.cv.height = r.height * dpr; this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      this.stars = Array.from({ length: 80 }, () => ({ a: Math.random() * Math.PI * 2, r: 0.4 + Math.random() * 0.12, p: Math.random() * 6.28 }));
      if (first) for (const n of this.nodes) { n.x = this.W / 2 + (Math.random() - 0.5) * 40; n.y = this.H / 2 + (Math.random() - 0.5) * 40; }
      this.heat(0.6);
    }
    heat(a) { this.alpha = Math.max(this.alpha, a); if (this.reduced) this.settle(); }
    settle() { for (let i = 0; i < 300; i++) this.tick(); this.alpha = 0; }

    // nodes: [{id, parent_id, title, kind}], decisions: [{id, node_id, text, status, proof}]
    setData(treeNodes, decisions) {
      const old = this.byId, N = [], L = [], by = new Map();
      const cx = (this.W || 600) / 2, cy = (this.H || 400) / 2;
      const add = (id, kind, data, parentId) => {
        const p = parentId ? by.get(parentId) : null, o = old.get(id);
        const n = o || { x: (p ? p.x : cx) + (Math.random() - 0.5) * 30, y: (p ? p.y : cy) + (Math.random() - 0.5) * 30, vx: 0, vy: 0 };
        Object.assign(n, { id, kind, data }); N.push(n); by.set(id, n);
        if (p) L.push([p, n]);
      };
      const depth = (n) => { let d = 0, cur = n; const m = new Map(treeNodes.map((x) => [x.id, x])); while (cur && cur.parent_id && d < 20) { cur = m.get(cur.parent_id); d++; } return d; };
      [...treeNodes].sort((a, b) => depth(a) - depth(b)).forEach((t) => add(t.id, t.parent_id ? t.kind : 'root', t, t.parent_id));
      const rootId = (N.find((n) => n.kind === 'root') || {}).id; // a record whose branch is missing hangs off the root
      decisions.forEach((d) => add(d.id, 'record', d, by.has(d.node_id) ? d.node_id : rootId));
      const fresh = N.length !== this.nodes.length;
      this.nodes = N; this.links = L; this.byId = by;
      this.heat(fresh ? 0.8 : 0.15);
    }
    select(id) { this.selected = id; }

    tick() {
      const N = this.nodes, k = Math.max(0.55, Math.min(this.W || 600, this.H || 400) / 480), cx = (this.W || 600) / 2, cy = (this.H || 400) / 2;
      for (let i = 0; i < N.length; i++) {
        const a = N[i];
        for (let j = i + 1; j < N.length; j++) {
          const b = N[j]; let dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy;
          if (d2 < 0.01) { dx = Math.random() - 0.5; dy = Math.random() - 0.5; d2 = 0.5; }
          const f = (1300 * k * k * WEIGHT[a.kind] * WEIGHT[b.kind]) / (d2 + 30), d = Math.sqrt(d2);
          const fx = (dx / d) * f, fy = (dy / d) * f; a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
        }
      }
      for (const [p, c] of this.links) {
        const dx = c.x - p.x, dy = c.y - p.y, d = Math.sqrt(dx * dx + dy * dy) || 1, rest = (REST[c.kind] || 50) * k;
        const f = (d - rest) * 0.05, fx = (dx / d) * f, fy = (dy / d) * f;
        c.vx -= fx; c.vy -= fy; p.vx += fx * 0.4; p.vy += fy * 0.4;
      }
      for (const n of N) {
        const g = n.kind === 'root' ? 0.05 : 0.0025;
        n.vx += (cx - n.x) * g; n.vy += (cy - n.y) * g;
        if (n === this.drag) { n.vx = n.vy = 0; continue; }
        n.vx *= 0.78; n.vy *= 0.78;
        const mx = n.kind === 'record' ? 14 : Math.min(60, this.W * 0.12), my = n.kind === 'record' ? 14 : 24; // room for branch names
        n.x = Math.min(this.W - mx, Math.max(mx, n.x + n.vx * this.alphaStep()));
        n.y = Math.min(this.H - my, Math.max(my, n.y + n.vy * this.alphaStep()));
      }
    }
    alphaStep() { return this.reduced ? 1 : Math.max(0.15, this.alpha); }

    color(n) {
      if (n.kind === 'root') return C.cream;
      if (n.kind === 'area') return C.gold;
      if (n.kind !== 'record') return C.cream;
      const s = n.data.proof && n.data.proof.status;
      return s === 'ok' ? C.gold : s === 'erased' ? C.dim : C.bad;
    }
    neighbours(n) { const s = new Set([n]); for (const [a, b] of this.links) { if (a === n) s.add(b); if (b === n) s.add(a); } return s; }

    frame(t) {
      if (!this.cv.isConnected) return;
      requestAnimationFrame(this.frame);
      if (!this.W) return;
      if (!this.reduced && (this.alpha > 0.02 || this.drag)) { this.tick(); this.alpha *= 0.985; }
      this.draw(t || 0);
    }

    draw(t) {
      const c = this.ctx, W = this.W, H = this.H, R = Math.min(W, H);
      c.clearRect(0, 0, W, H);
      for (const s of this.stars) { // the faint outer ring, like orphan notes in Obsidian
        c.globalAlpha = this.reduced ? 0.25 : 0.14 + 0.12 * Math.sin(t / 900 + s.p);
        c.fillStyle = C.cream; c.beginPath(); c.arc(W / 2 + Math.cos(s.a) * s.r * R * 1.05, H / 2 + Math.sin(s.a) * s.r * R * 0.95, 1.1, 0, 7); c.fill();
      }
      const focus = this.hover ? this.neighbours(this.hover) : null;
      c.lineWidth = 1;
      for (const [a, b] of this.links) {
        const on = focus && focus.has(a) && focus.has(b);
        c.globalAlpha = focus ? (on ? 0.9 : 0.06) : 1; c.strokeStyle = on ? C.hi : C.line;
        c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(b.x, b.y); c.stroke();
      }
      for (const n of this.nodes) {
        const dim = focus && !focus.has(n), col = this.color(n), r = SIZE[n.kind] || 4;
        const tampered = n.kind === 'record' && n.data.proof && (n.data.proof.status === 'tampered' || n.data.proof.status === 'unanchored');
        c.globalAlpha = dim ? 0.18 : 1;
        if (tampered && !this.reduced) { // a soft red pulse
          c.globalAlpha = (dim ? 0.1 : 0.35) * (0.5 + 0.5 * Math.sin(t / 380));
          c.fillStyle = C.bad; c.beginPath(); c.arc(n.x, n.y, r + 5, 0, 7); c.fill(); c.globalAlpha = dim ? 0.18 : 1;
        }
        if (n.kind === 'root' || n === this.hover) { c.shadowColor = n.kind === 'root' ? 'rgba(242,182,50,.8)' : col; c.shadowBlur = 18; }
        if (n.kind === 'record' && n.data.status === 'erased') { c.strokeStyle = col; c.lineWidth = 1.4; c.beginPath(); c.arc(n.x, n.y, r, 0, 7); c.stroke(); c.lineWidth = 1; }
        else { c.fillStyle = col; c.beginPath(); c.arc(n.x, n.y, n === this.hover ? r + 1.5 : r, 0, 7); c.fill(); }
        c.shadowBlur = 0;
        if (n.id === this.selected) { c.strokeStyle = C.gold; c.lineWidth = 1.5; c.beginPath(); c.arc(n.x, n.y, r + 5, 0, 7); c.stroke(); c.lineWidth = 1; }
        if (n.kind !== 'record') { // branch names are always visible
          c.globalAlpha = dim ? 0.2 : n.kind === 'root' ? 1 : 0.82;
          c.fillStyle = C.cream; c.textAlign = 'center';
          c.font = n.kind === 'root' ? '800 13px Nunito, sans-serif' : n.kind === 'area' ? '700 12px "DM Sans", sans-serif' : '500 11px "DM Sans", sans-serif';
          c.fillText(this.label(n), n.x, n.y + r + 14);
        }
      }
      c.globalAlpha = 1;
      if (this.hover && this.hover.kind === 'record') this.tip(this.hover);
    }

    tip(n) {
      const c = this.ctx, text = this.label(n), max = Math.min(260, this.W - 24);
      c.font = '500 12px "DM Sans", sans-serif';
      const words = text.split(' '), lines = []; let cur = '';
      for (const w of words) { const nx = cur ? cur + ' ' + w : w; if (c.measureText(nx).width > max - 20 && cur) { lines.push(cur); cur = w; } else cur = nx; }
      if (cur) lines.push(cur);
      const show = lines.slice(0, 3), w = Math.min(max, Math.max(...show.map((l) => c.measureText(l).width)) + 20), h = show.length * 16 + 14;
      let x = n.x + 12, y = n.y - h - 8; if (x + w > this.W - 8) x = n.x - w - 12; if (y < 8) y = n.y + 12;
      c.fillStyle = 'rgba(17,17,16,.94)'; c.strokeStyle = 'rgba(244,242,236,.2)';
      c.beginPath(); c.roundRect(x, y, w, h, 10); c.fill(); c.stroke();
      c.fillStyle = C.cream; c.textAlign = 'left';
      show.forEach((l, i) => c.fillText(i === 2 && lines.length > 3 ? l + '…' : l, x + 10, y + 20 + i * 16));
    }

    bind() {
      const at = (e) => { const r = this.cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
      const hit = (x, y) => { let best = null, bd = 1e9; for (const n of this.nodes) { const d = Math.hypot(n.x - x, n.y - y), lim = (SIZE[n.kind] || 4) + 7; if (d < lim && d < bd) { best = n; bd = d; } } return best; };
      let down = null;
      this.cv.addEventListener('pointermove', (e) => {
        const [x, y] = at(e);
        if (this.drag) { this.drag.x = x; this.drag.y = y; this.heat(0.3); if (down && Math.hypot(x - down[0], y - down[1]) > 4) down.moved = true; return; }
        this.hover = hit(x, y); this.cv.style.cursor = this.hover ? (this.hover.kind === 'record' ? 'pointer' : 'grab') : 'default';
      });
      this.cv.addEventListener('pointerdown', (e) => {
        const [x, y] = at(e), n = hit(x, y); if (!n) return;
        this.drag = n; down = [x, y]; down.moved = false; this.cv.setPointerCapture(e.pointerId); this.cv.style.cursor = 'grabbing';
      });
      const up = () => {
        if (this.drag && down && !down.moved && this.drag.kind === 'record') { this.selected = this.drag.id; this.onSelect(this.drag.id); }
        this.drag = null; down = null; this.heat(0.25);
      };
      this.cv.addEventListener('pointerup', up); this.cv.addEventListener('pointercancel', up);
      this.cv.addEventListener('pointerleave', () => { if (!this.drag) this.hover = null; });
    }
  }
  window.MemoryGraph = MemoryGraph;
})();
