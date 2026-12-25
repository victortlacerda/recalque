// Desenho da seção com as medidas editáveis (verde = se digita no desenho) e gráficos do resultado.
"use strict";
const CORES = ["#155a8a", "#c25a00", "#1b7a3d", "#7b3fa0", "#b3261e", "#00838f", "#6d4c41", "#455a64"];
let ultimo = null;
const escalar = (v) => typeof v === "number" || typeof v === "string" && v.trim() !== "" && isFinite(Number(v.trim().replace(",", ".")));
function secao(m) {
  ultimo = m;
  const div = $("secao"), W = Math.max(280, div.clientWidth), C = [], { x_min: x0, x_max: x1 } = m, zb = Vista3D.fundo(m), sup = Vista3D.superficie(m), zem = Vista3D.zem;
  const carga = m.etapas.some((e) => e.sobrecargas.length), zt = Math.max(...sup.map((p) => p[1]), ...m.etapas.flatMap((e) => e.sobrecargas.map((q) => q.z ?? -1e9)));
  const ESQ = 74, DIR = 10, TOPO = carga ? 112 : 50, PE = 40, k = Math.min((W - ESQ - DIR) / (x1 - x0), 420 / (zt - zb)), Hh = Math.round(TOPO + (zt - zb) * k + PE);
  const meio = ESQ + (W - ESQ - DIR - (x1 - x0) * k) / 2, px = (x) => meio + (x - x0) * k, pz = (z) => TOPO + (zt - z) * k, S = ([x, z]) => `${px(x).toFixed(1)},${pz(z).toFixed(1)}`, P = (l) => l.map(S).join(" ");
  const V = "#1b7a3d", caixa = (id, x, z, rot, antes = "", w = 54) => C.push({ id, x, z, rot, antes, w });
  let s = `<svg viewBox="0 0 ${W} ${Hh}" width="${W}" height="${Hh}" font-family="Segoe UI,Arial" font-size="11"><defs><marker id="mv" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1L7 4L0 7" fill="none" stroke="context-stroke"/></marker></defs>`;
  const linha = (x, z, u, v) => { s += `<line x1="${x}" y1="${z}" x2="${u}" y2="${v}" stroke="${V}" marker-start="url(#mv)" marker-end="url(#mv)"/>`; };
  const guia = (x, z, u, v) => { s += `<line x1="${x}" y1="${z}" x2="${u}" y2="${v}" stroke="${V}" stroke-width=".6"/>`; };
  // camadas
  let alto = m.terreno;
  m.camadas.forEach((c, i) => {
    const b = c.base || [[x0, zb], [x1, zb]], bb = b.map((p) => [p[0], Math.max(p[1], zb)]);
    s += `<polygon points="${P([...alto, ...[...bb].reverse()])}" fill="${Vista3D.SOLOS[i % 6]}" stroke="#a58a55" stroke-width=".8"/>`;
    s += `<text x="${px(x1) - 5}" y="${pz(zem(alto, x1)) + 30}" text-anchor="end">${esc(c.nome)}</text>`;
    const xe = px(x0) - 12, za = zem(alto, x0), z2 = zem(bb, x0);
    if (c.base) {
      const q = caso.camadas[i], porBase = q.base != null && q.base !== "" && !(Array.isArray(q.base) && !q.base.length);
      if (!porBase) { guia(px(x0), pz(za), xe - 3, pz(za)); guia(px(x0), pz(z2), xe - 3, pz(z2)); linha(xe, pz(za), xe, pz(z2)); caixa(`camadas.${i}.espessura`, xe - 28, (pz(za) + pz(z2)) / 2, `espessura de ${c.nome} (m)`); }
      else if (escalar(q.base)) caixa(`camadas.${i}.base`, xe - 28, pz(z2), `cota da base de ${c.nome} (m)`, "z ", 62);
    }
    alto = bb;
  });
  // aterros
  m.etapas.forEach((e) => e.aterros.forEach((a) => {
    const p = a.pontos, i = e.n - 2, at = caso.etapas[i].aterro, id = `etapas.${i}.aterro.`, n = `aterro da etapa ${e.n}`;
    s += `<polygon points="${P([...p, ...a.sob.filter((q) => q[0] > p[0][0] && q[0] < p.at(-1)[0]).reverse()])}" fill="#c9ccd1" stroke="#333" stroke-width="1.4"/>`;
    const f = at.forma || "pontos";
    if (f === "pontos") { p.forEach((q, j) => { s += `<circle cx="${px(q[0])}" cy="${pz(q[1])}" r="2.6" fill="${V}"/>`; caixa(`${id}pontos.${j}`, px(q[0]), pz(q[1]) - 14, `ponto ${j + 1} do ${n}: x z (m)`, "", 78); }); return; }
    const c = p.reduce((o, q, j) => q[1] === Number(at.cota) || Math.abs(q[1] - at.cota) < 0.011 ? [...o, j] : o, []), a1 = p[c[0]], a2 = p[c.at(-1)], z = pz(a1[1]) - 12;
    guia(px(a1[0]), pz(a1[1]), px(a1[0]), z - 3); guia(px(a2[0]), pz(a2[1]), px(a2[0]), z - 3); linha(px(a1[0]), z, px(a2[0]), z);
    caixa(id + "crista", (px(a1[0]) + px(a2[0])) / 2, z - 12, `largura da crista do ${n} (m)`);
    caixa(id + "cota", px(a2[0]) + 36, pz(a2[1]) - 6, `cota da crista do ${n} (m)`, "z ", 62);
    s += `<line x1="${px(at.xc)}" y1="${pz(at.cota)}" x2="${px(at.xc)}" y2="${pz(zem(a.sob, at.xc))}" stroke="${V}" stroke-dasharray="8 3 2 3" stroke-width=".8"/>`;
    caixa(id + "xc", px(at.xc), (pz(at.cota) + pz(zem(a.sob, at.xc))) / 2, `x do eixo do ${n} (m)`, "x ", 62);
    const e1 = p[c[0] - 1], e2 = p[c.at(-1) + 1];
    caixa(id + "ne", (px(a1[0]) + px(e1[0])) / 2, (pz(a1[1]) + pz(e1[1])) / 2, `talude esquerdo do ${n}, 1:n`, "1:", 62); caixa(id + "nd", (px(a2[0]) + px(e2[0])) / 2, (pz(a2[1]) + pz(e2[1])) / 2, `talude direito do ${n}, 1:n`, "1:", 62);
    if (f === "bermas") {
      const b = p[c[0] - 2], zc = pz(b[1]) - 10; linha(px(b[0]), zc, px(e1[0]), zc); caixa(id + "lb", (px(b[0]) + px(e1[0])) / 2, zc - 12, `largura da berma do ${n} (m)`);
      caixa(id + "zb", px(p[c.at(-1) + 2][0]) + 34, pz(b[1]) - 4, `cota da berma do ${n} (m)`, "z ", 62);
    }
  }));
  s += `<polyline points="${P(sup)}" fill="none" stroke="#5d4037" stroke-width="1.6"/>`;
  // drenos verticais
  m.etapas.forEach((e) => (e.drenos || []).forEach((q, j) => {
    const id = `etapas.${e.n - 2}.drenos.${j}.`, N = Math.max(2, Math.min(40, Math.floor(q.l / q.b) + 1)), za = (x) => q.z ?? zem(e.superficie, x);
    for (let i = 0; i < N; i++) { const x = q.x + q.l * i / (N - 1); s += `<line x1="${px(x)}" y1="${pz(za(x))}" x2="${px(x)}" y2="${pz(za(x) - q.lp)}" stroke="#00695c" stroke-width="1.3" stroke-dasharray="5 2"/>`; }
    const zf = pz(za(q.x) - q.lp);
    caixa(id + "b", px(q.x + q.l / 2), pz(za(q.x + q.l / 2) - q.lp) + 13, `${q.nome}: espaçamento b (m)`, "b ", 62); caixa(id + "lp", px(q.x) - 34, (pz(za(q.x)) + zf) / 2, `${q.nome}: comprimento vertical lp (m)`, "lp ", 66);
  }));
  // sobrecargas
  m.etapas.forEach((e) => e.sobrecargas.forEach((q, j) => {
    const id = `etapas.${e.n - 2}.sobrecargas.${j}.`, n = q.nome, l = q.l || 0, N = l ? Math.max(3, Math.min(14, Math.round(l * k / 16))) : 1, T = 24, X = [px(q.x), px(q.x + l)];
    let topo = 1e9;
    for (let i = 0; i < N; i++) { const x = q.x + (N > 1 ? l * i / (N - 1) : 0), z = pz(q.z ?? zem(sup, x)); topo = Math.min(topo, z - T); s += `<path d="M${px(x)} ${z - T}V${z - 2}m-3 -5l3 5l3 -5" stroke="#c62828" fill="none"/>`; }
    if (l) s += `<line x1="${X[0]}" y1="${pz(q.z ?? zem(sup, q.x)) - T}" x2="${X[1]}" y2="${pz(q.z ?? zem(sup, q.x + l)) - T}" stroke="#c62828"/>`;
    caixa(id + "q", (X[0] + X[1]) / 2, topo - 11, `${n}: intensidade (${q.tipo === "concentrated" ? "kN" : q.tipo === "line" ? "kN/m" : "kPa"})`, "q ", 62);
    if (q.tipo === "trapezoidal") caixa(id + "q2", X[1], topo - 11, `${n}: q2 (kPa)`, "q2 ", 66);
    if (l) { const zc = topo - 26; guia(X[0], topo, X[0], zc - 3); guia(X[1], topo, X[1], zc - 3); linha(X[0], zc, X[1], zc); caixa(id + "l", (X[0] + X[1]) / 2, zc - 12, `${n}: comprimento l (m)`); }
    caixa(id + "x", X[0] - 34, topo + 8, `${n}: x de início (m)`, "x ", 62);
  }));
  // água, base incompressível, terreno e limites
  if (m.na) { s += `<polyline points="${P(m.na)}" fill="none" stroke="#1565c0" stroke-width="1.6" stroke-dasharray="7 4"/>`; if (escalar(caso.na)) caixa("na", px(x0) + 46, pz(m.na[0][1]) + 13, "cota do nível d'água (m)", "NA ", 74); }
  if (m.inc) {
    s += `<polyline points="${P(m.inc)}" fill="none" stroke="#3e2723" stroke-width="2.6"/>`;
    for (let x = px(x0); x < px(x1) - 8; x += 12) { const z = pz(zem(m.inc, x0 + (x - px(x0)) / k)); s += `<path d="M${x + 8} ${z}l-6 7" stroke="#3e2723"/>`; }
    if (escalar(caso.incompressivel)) caixa("incompressivel", (px(x0) + px(x1)) / 2, pz(m.inc[0][1]) - 13, "cota da base incompressível (m)", "base ", 84);
  }
  const t = terrenoUI();
  if (t.forma === "plano") caixa("terreno_ui.z", px(x1) - 36, pz(m.terreno[0][1]) - 12, "cota do terreno (m)", "z ", 62);
  if (t.forma === "inclinado") { caixa("terreno_ui.ze", px(x0) + 34, pz(m.terreno[0][1]) - 12, "cota do terreno à esquerda (m)", "z ", 62); caixa("terreno_ui.zd", px(x1) - 36, pz(m.terreno.at(-1)[1]) - 12, "cota do terreno à direita (m)", "z ", 62); }
  s += `<line x1="${px(x0)}" y1="${pz(zb) + 14}" x2="${px(x1)}" y2="${pz(zb) + 14}" stroke="#222"/>`;
  const passo = [1, 2, 5, 10, 20, 50, 100].find((p) => p * k > 46) || 200;
  for (let x = Math.ceil(x0 / passo) * passo; x <= x1; x += passo) if (px(x) > px(x0) + 40 && px(x) < px(x1) - 40) s += `<path d="M${px(x)} ${pz(zb) + 11}v6" stroke="#222"/><text x="${px(x)}" y="${pz(zb) + 29}" text-anchor="middle">${x}</text>`;
  caixa("x_min", px(x0) + 16, pz(zb) + 27, "x mínimo do modelo (m)", "x "); caixa("x_max", px(x1) - 20, pz(zb) + 27, "x máximo do modelo (m)", "x ");
  // caixas: afasta as que se sobrepõem
  const AL = 20, postas = [];
  for (const c of C) {
    const lim = (x) => Math.max(c.w / 2 + 1, Math.min(W - c.w / 2 - 1, x)), z0 = Math.max(10, Math.min(Hh - 10, c.z)); let achou = [lim(c.x), z0];
    for (const [dx, dz] of [[0, 0], [0, -AL], [0, AL], [c.w, 0], [-c.w, 0], [0, -2 * AL], [0, 2 * AL], [c.w, -AL], [-c.w, -AL], [c.w, AL], [-c.w, AL], [2 * c.w, 0], [-2 * c.w, 0]]) {
      const x = lim(c.x + dx), z = z0 + dz;
      if (z >= 10 && z <= Hh - 10 && !postas.some((q) => Math.abs(q.x - x) < (q.w + c.w) / 2 && Math.abs(q.z - z) < AL)) { achou = [x, z]; break; }
    }
    [c.x, c.z] = achou; postas.push(c);
  }
  const ed = document.activeElement, foco = ed?.dataset?.cota, texto = ed?.value, sel = foco && [ed.selectionStart, ed.selectionEnd];
  div.style.height = Hh + "px";
  div.innerHTML = s + "</svg>" + C.map((c) => {
    const v = c.id.startsWith("terreno_ui.") ? t[c.id.slice(11)] : pegar(c.id), par = Array.isArray(v);
    return `<label class="cota" style="left:${c.x}px;top:${c.z}px" title="${esc(c.rot)}">${c.antes}<input ${par ? 'style="width:70px"' : ""} inputmode="decimal" data-cota="${c.id}" aria-label="${esc(c.rot)}" value="${par ? v.map((q) => br(q)).join("  ") : br(v)}"></label>`;
  }).join("");
  if (foco) { const i = div.querySelector(`[data-cota="${foco}"]`); if (i) { i.focus(); i.value = texto; i.setSelectionRange(...sel); } }
}

// ---------------------------------------------------------------- gráficos do resultado
function marcas(a, b, n) { const d = (b - a) / n || 1, p = 10 ** Math.floor(Math.log10(d)), q = [1, 2, 5, 10].map((f) => f * p).find((f) => f >= d - 1e-12), l = []; for (let v = Math.ceil(a / q - 1e-9) * q; v <= b + 1e-9 * q; v += q) l.push(Math.abs(v) < 1e-12 ? 0 : v); return l; }
const curto = (v) => Number(v).toLocaleString("pt-BR", { maximumFractionDigits: 3 });
function grafico({ curvas, xr, yr, nx, ny, W = 520, H = 210, ponto }) {        // y cresce para baixo; legenda fora das curvas
  const E = 54, D = 14, T = 30, B = 14, X = (x) => E + (x - xr[0]) / (xr[1] - xr[0] || 1) * (W - E - D), Y = (y) => T + (y - yr[0]) / (yr[1] - yr[0] || 1) * (H - T - B);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(ny)} por ${esc(nx)}" font-family="Segoe UI,Arial" font-size="11">`;
  for (const v of marcas(...xr, 7)) s += `<path d="M${X(v)} ${T}V${H - B}" stroke="#e3e7eb"/><text x="${X(v)}" y="${T - 5}" text-anchor="middle">${curto(v)}</text>`;
  for (const v of marcas(...yr, 5)) s += `<path d="M${E} ${Y(v)}H${W - D}" stroke="#e3e7eb"/><text x="${E - 5}" y="${Y(v) + 4}" text-anchor="end">${curto(v)}</text>`;
  s += `<path d="M${E} ${H - B}V${T}H${W - D}" stroke="#333" fill="none"/><text x="${W - D}" y="12" text-anchor="end">${nx}</text><text transform="translate(12 ${(H + T) / 2}) rotate(-90)" text-anchor="middle">${ny}</text>`;
  for (const c of curvas) s += `<polyline points="${c.x.map((x, i) => `${X(x).toFixed(1)},${Y(c.y[i]).toFixed(1)}`).join(" ")}" fill="none" stroke="${c.cor}" stroke-width="1.8" ${c.tr ? `stroke-dasharray="${c.tr}"` : ""}/>`;
  if (ponto) { const px = X(ponto.x), py = Y(ponto.y), dir = px < W * 0.6, ab = ponto.abaixo; s += `<circle cx="${px}" cy="${py}" r="3.4" fill="#111"/><text x="${ab ? Math.max(E + 80, Math.min(W - 90, px)) : px + (dir ? 7 : -7)}" y="${py + (ab ? 16 : 4)}" text-anchor="${ab ? "middle" : dir ? "start" : "end"}" font-weight="600" stroke="#fff" stroke-width="3" paint-order="stroke">${esc(ponto.t)}</text>`; }
  return s + "</svg>" + `<p class="legenda">${curvas.map((c) => `<span><i style="border-top:2px ${c.tr ? "dashed" : "solid"} ${c.cor}"></i>${esc(c.nome)}</span>`).join("")}</p>`;
}
