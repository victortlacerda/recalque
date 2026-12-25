// Vista 3D: o corte extrudado, como a do GEO5 (camadas coloridas, aterro em cinza, cargas em vermelho). Canvas 2D com projeção própria.
"use strict";
(function () {
  const SOLOS = ["#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0"];
  const st = { giro: 32, altura: 26, zoom: 1, m: null, cv: null }, rad = (g) => g * Math.PI / 180;
  const zem = (p, x) => { if (x <= p[0][0]) return p[0][1]; for (let i = 0; i < p.length - 1; i++) if (x <= p[i + 1][0]) return p[i][1] + (x - p[i][0]) * (p[i + 1][1] - p[i][1]) / (p[i + 1][0] - p[i][0]); return p[p.length - 1][1]; };
  const fundo = (m) => { const L = m.x_max - m.x_min; return m.inc ? Math.min(...m.inc.map((p) => p[1])) - 0.03 * L : Math.min(...m.terreno.map((p) => p[1]), ...m.camadas.flatMap((c) => c.base ? c.base.map((p) => p[1]) : [])) - 0.22 * L; };
  function superficie(m) {
    let s = m.terreno;
    for (const e of m.etapas) for (const a of e.aterros) { const p = a.pontos; s = [...a.sob.filter((q) => q[0] < p[0][0]), ...p, ...a.sob.filter((q) => q[0] > p[p.length - 1][0])]; }
    return s.filter((p) => p[0] >= m.x_min && p[0] <= m.x_max);
  }
  function desenhar(cv, m) {
    if (!st.cv) {
      st.cv = cv; let ant = null;
      cv.addEventListener("pointerdown", (e) => { ant = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); });
      cv.addEventListener("pointermove", (e) => {
        if (!ant) return;
        st.giro = Math.max(-80, Math.min(80, st.giro + (e.clientX - ant[0]) * 0.4)); st.altura = Math.max(0, Math.min(80, st.altura + (e.clientY - ant[1]) * 0.4));
        ant = [e.clientX, e.clientY]; render();
      });
      cv.addEventListener("pointerup", () => { ant = null; });
      cv.addEventListener("wheel", (e) => { e.preventDefault(); st.zoom = Math.max(0.5, Math.min(4, st.zoom * (e.deltaY < 0 ? 1.1 : 0.9))); render(); }, { passive: false });
      cv.addEventListener("dblclick", () => { Object.assign(st, { giro: 32, altura: 26, zoom: 1 }); render(); });
      new ResizeObserver(render).observe(cv);
    }
    st.m = m; render();
  }
  function render() {
    const m = st.m, cv = st.cv; if (!m || !cv.clientWidth) return;
    const W = cv.clientWidth, Hh = cv.clientHeight, dpr = window.devicePixelRatio || 1; cv.width = W * dpr; cv.height = Hh * dpr;
    const g = cv.getContext("2d"); g.scale(dpr, dpr); g.lineJoin = "round";
    const { x_min: x0, x_max: x1 } = m, zb = fundo(m), Lx = x1 - x0, L = 0.6 * Lx, sup = superficie(m);
    const c = Math.cos(rad(st.giro)), s = Math.sin(rad(st.giro)), ca = Math.cos(rad(st.altura)), sa = Math.sin(rad(st.altura));
    const P = (x, z, y) => [x * c - y * s, -z * ca - (y * c + x * s) * sa], F = [];                 // y da tela para baixo
    const lado = s > 0 ? x0 : x1; if (Math.abs(s) > 1e-6) F.push({ pts: [P(lado, zb, 0), P(lado, zem(sup, lado), 0), P(lado, zem(sup, lado), L), P(lado, zb, L)], cor: "#d8c48c", b: "#8a6d3b" });
    const tr = sup.slice(0, -1).map((p, i) => [p, sup[i + 1]]).sort((a, b) => s >= 0 ? b[0][0] - a[0][0] : a[0][0] - b[0][0]);
    for (const [p, q] of tr) {
      const n = [-(q[1] - p[1]), q[0] - p[0]]; if (n[0] * -s * ca + n[1] * sa <= 0) continue;     // virada para o outro lado
      const at = zem(sup, (p[0] + q[0]) / 2) > zem(m.terreno, (p[0] + q[0]) / 2) + 0.02;
      F.push({ pts: [P(...p, 0), P(...q, 0), P(...q, L), P(...p, L)], cor: at ? "#d3d6da" : "#efe0a8", b: at ? "#555" : "#8a6d3b" });
    }
    let alto = m.terreno;
    m.camadas.forEach((cm, i) => { const b = cm.base || [[x0, zb], [x1, zb]]; F.push({ pts: [...alto, ...[...b].reverse()].map((p) => P(p[0], Math.max(zb, p[1]), 0)), cor: SOLOS[i % 6], b: "#8a6d3b" }); alto = b; });
    for (const e of m.etapas) for (const a of e.aterros) { const p = a.pontos; F.push({ pts: [...p, ...a.sob.filter((q) => q[0] > p[0][0] && q[0] < p[p.length - 1][0]).reverse()].map((q) => P(...q, 0)), cor: "#bfc3c9", b: "#333" }); }
    const setas = [], u = 0.07 * Lx;
    for (const e of m.etapas) for (const q of e.sobrecargas) {
      const l = q.l || 0, ys = q.tipo === "line" ? [0, 1 / 3, 2 / 3, 1].map((t) => t * L) : [0, 1 / 3, 2 / 3, 1].map((t) => t * Math.min(L, q.b || L)), xs = l ? [0, .25, .5, .75, 1].map((t) => q.x + t * l) : [q.x];
      for (const y of ys) for (const x of xs) { const z = q.z ?? zem(sup, x); setas.push([P(x, z + u, y), P(x, z, y)]); }
    }
    const T = [...F.flatMap((f) => f.pts), ...setas.flat()], X = T.map((p) => p[0]), Y = T.map((p) => p[1]), [ax, bx, ay, by] = [Math.min(...X), Math.max(...X), Math.min(...Y), Math.max(...Y)];
    const k = st.zoom * Math.min((W - 24) / (bx - ax), (Hh - 24) / (by - ay)), S = ([x, y]) => [W / 2 + (x - (ax + bx) / 2) * k, Hh / 2 + (y - (ay + by) / 2) * k];
    for (const f of F) { g.beginPath(); f.pts.forEach((p, i) => g[i ? "lineTo" : "moveTo"](...S(p))); g.closePath(); g.fillStyle = f.cor; g.fill(); g.strokeStyle = f.b; g.lineWidth = 1; g.stroke(); }
    const linha = (p, cor, w, tr) => { g.beginPath(); p.forEach((q, i) => g[i ? "lineTo" : "moveTo"](...S(P(q[0], q[1], 0)))); g.strokeStyle = cor; g.lineWidth = w; g.setLineDash(tr); g.stroke(); g.setLineDash([]); };
    if (m.na) linha(m.na, "#1565c0", 1.4, [7, 4]); if (m.inc) linha(m.inc, "#4e342e", 2.4, []);
    const seta = (a, b, cor) => { const t = Math.atan2(b[1] - a[1], b[0] - a[0]); g.strokeStyle = g.fillStyle = cor; g.lineWidth = 1.2; g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke(); g.beginPath(); g.moveTo(...b); for (const d of [-.4, .4]) g.lineTo(b[0] - 7 * Math.cos(t + d), b[1] - 7 * Math.sin(t + d)); g.fill(); };
    setas.forEach(([a, b]) => seta(S(a), S(b), "#c62828"));
    g.font = "11px Segoe UI, Arial"; const zo = zem(sup, x0), o = S(P(x0, zo, 0));
    for (const [d, n] of [[[u * 1.3, 0], "x"], [[0, u * 1.3], "z"]]) { const b = S(P(x0 + d[0], zo + d[1], 0)); seta(o, b, "#111"); g.fillText(n, b[0] + 5, b[1] + 4); }
  }
  window.Vista3D = { desenhar, SOLOS, zem, fundo, superficie };
})();
