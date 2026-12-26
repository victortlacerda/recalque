"use strict";
const $ = (id) => document.getElementById(id), $$ = (s) => [...document.querySelectorAll(s)];
const br = (v, c = 2) => v == null || v === "" ? "–" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let cat = null, caso = null, exemplos = [], pedido = 0, relogio = null;

async function api(url, corpo) {
  const r = await fetch(url, corpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
  const d = await r.json();
  if (!r.ok || d.erro && url !== "/api/estado") throw new Error(d.erro || r.statusText);
  return d;
}
const valor = (el) => el.type === "checkbox" ? el.checked : el.type === "number" ? (el.value === "" ? null : Number(el.value)) : el.value;
const textoPontos = (p) => Array.isArray(p) ? p.map((q) => q.join(" ")).join("; ") : p ?? "";
const lerPontos = (t) => String(t).split(/[;\n]/).map((q) => q.trim().replace(/,/g, ".").split(/\s+/).map(Number)).filter((q) => q.length === 2 && q.every(isFinite));
// Todo campo aponta para um caminho dentro do caso, como "camadas.0.Eoed".
const pegar = (c) => c.split(".").reduce((o, k) => o?.[k], caso);
function por(c, v) { const p = c.split("."), u = p.pop(); let o = caso; for (const k of p) o = o[k] ??= {}; o[u] = v; }
const PREFIXO = { c: "", a: "adensamento.", s: "secundario.", u: "furos.", q: "camadas.", p: "" };
const caminho = (el) => { for (const k in PREFIXO) if (el.dataset[k] !== undefined) return PREFIXO[k] + el.dataset[k]; return null; };
const opcoes = (o, v) => Object.entries(o).map(([k, t]) => `<option value="${esc(k)}"${String(k) === String(v) ? " selected" : ""}>${esc(t)}</option>`).join("");
const entrada = (rot, c, dica = "", tipo = "number", cl = "") => `<label class="${cl}">${rot}<input data-p="${c}" type="${tipo}" step="any" value="${esc(textoPontos(pegar(c)))}">${dica && `<span class="dica">${dica}</span>`}</label>`;
const escolha = (rot, c, o, dica = "", refaz = true) => `<label>${rot}<select data-p="${c}"${refaz ? " data-refaz" : ""}>${opcoes(o, pegar(c))}</select>${dica && `<span class="dica">${dica}</span>`}</label>`;

// ---------------------------------------------------------------- terreno
const TERRENOS = [["plano", "horizontal", "2,16 52,16"], ["inclinado", "inclinado", "2,28 52,10"], ["geral", "por pontos", "2,26 16,26 28,12 40,16 52,10"]];
const ATERROS = [["", "sem aterro", ""], ["trapezio", "trapézio", "4,34 18,14 36,14 50,34"], ["bermas", "trapézio com bermas", "2,34 9,25 16,25 23,12 31,12 38,25 45,25 52,34"], ["pontos", "por pontos", "3,34 14,20 26,11 40,17 51,34"]];
const figura = (l, ativa, at) => l.map(([id, n, p]) => `<button type="button" title="${n}" aria-label="${n}" data-id="${id}" class="${id === ativa ? "ativa" : ""}"><svg viewBox="0 0 54 48">${!p ? '<path d="M4 34H50" stroke="#5d4037" stroke-width="2"/>' : at ? `<path d="M1 34H53" stroke="#5d4037" stroke-width="1.5"/><polygon points="${p}" fill="#bfc3c9" stroke="#222"/>` : `<polygon points="${p} 52,44 2,44" fill="#f6dd8a"/><polyline points="${p}" fill="none" stroke="#5d4037" stroke-width="2"/>`}</svg></button>`).join("");
let tUI = null;
function terrenoUI() {
  if (tUI) return tUI;
  const t = caso.terreno ?? 0, p = Array.isArray(t) ? t : escalar(t) || t === "" ? null : lerPontos(t);
  if (!p) return tUI = { forma: "plano", z: Number(String(t).replace(",", ".")) || 0 };
  return tUI = p.length === 2 && p[0][0] === caso.x_min && p[1][0] === caso.x_max ? { forma: "inclinado", ze: p[0][1], zd: p[1][1] } : { forma: "geral", pontos: textoPontos(p) };
}
function gravarTerreno() {
  const t = terrenoUI();
  caso.terreno = t.forma === "plano" ? t.z : t.forma === "inclinado" ? [[caso.x_min, t.ze], [caso.x_max, t.zd]] : t.pontos;
}
function mostrarTerreno() {
  const t = terrenoUI(), c = (r, k, d = "") => `<label>${r}<input data-terreno="${k}" type="number" step="any" value="${t[k] ?? ""}">${d}</label>`;
  $("terrenos").innerHTML = figura(TERRENOS, t.forma, false);
  $("campos-terreno").innerHTML = t.forma === "plano" ? c("Cota do terreno z (m)", "z") : t.forma === "inclinado" ? c("Cota à esquerda (m)", "ze") + c("Cota à direita (m)", "zd")
    : `<label class="largo">Pontos x z (m)<input data-terreno="pontos" type="text" value="${esc(t.pontos)}"><span class="dica">Da esquerda para a direita, separados por ponto e vírgula.</span></label>`;
}
$("terrenos").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return;
  const a = terrenoUI(), p = Array.isArray(ultimo?.terreno) ? ultimo.terreno : [[caso.x_min, 0], [caso.x_max, 0]], f = b.dataset.id;
  if (f !== a.forma) { tUI = f === "plano" ? { forma: f, z: p[0][1] } : f === "inclinado" ? { forma: f, ze: p[0][1], zd: p.at(-1)[1] } : { forma: f, pontos: textoPontos(p) }; gravarTerreno(); mostrarTerreno(); mudou(); }
};

// ---------------------------------------------------------------- listas do formulário
function mostrarCamadas() {
  const n = caso.camadas.length;
  document.querySelector("#camadas tbody").innerHTML = caso.camadas.map((s, i) => `<tr><td><input data-p="camadas.${i}.nome" data-nomes type="text" aria-label="nome da camada ${i + 1}" value="${esc(s.nome ?? "")}"></td>` + (i === n - 1 ? '<td colspan="2" class="dica">até o fundo do modelo</td>' :
    `<td><input data-p="camadas.${i}.espessura" type="number" step="any" aria-label="espessura da camada ${i + 1}" value="${s.espessura ?? ""}"></td><td><input data-p="camadas.${i}.base" type="text" aria-label="base da camada ${i + 1}" value="${esc(textoPontos(s.base))}"></td>`) +
    `<td><button type="button" data-tirar="camadas.${i}" aria-label="remover camada ${i + 1}"${n === 1 ? " disabled" : ""}>×</button></td></tr>`).join("");
  $$(".lista-camadas").forEach((s) => { const k = s.dataset.a; s.innerHTML = caso.camadas.map((q, i) => `<option value="${i + 1}">${i + 1}: ${esc(q.nome ?? "")}</option>`).join(""); s.value = caso.adensamento[k] ?? 1; });
}
const mostrarSolos = () => $("solos").replaceChildren(...caso.camadas.map((s, i) => blocoSolo(caso, s, i, cat)));
function mostrarAterros() {
  document.querySelector("#aterros tbody").innerHTML = caso.solos_aterro.map((s, i) => `<tr><td><input data-p="solos_aterro.${i}.nome" data-nomes type="text" aria-label="nome do solo de aterro" value="${esc(s.nome ?? "")}"></td>` +
    ["gamma", "gamma_sat"].map((k) => `<td><input data-p="solos_aterro.${i}.${k}" type="number" step="any" aria-label="${k}" value="${s[k] ?? ""}"></td>`).join("") + `<td><button type="button" data-tirar="solos_aterro.${i}" aria-label="remover solo de aterro">×</button></td></tr>`).join("");
}
function blocoCarga(i, j, q) {
  const c = `etapas.${i}.sobrecargas.${j}.`, conc = q.tipo === "concentrated", lin = q.tipo === "line";
  return `<div class="sob"><button type="button" class="fechar" data-tirar="etapas.${i}.sobrecargas.${j}" aria-label="remover sobrecarga">×</button><div class="campos">` +
    escolha("Tipo", c + "tipo", cat.sobrecargas) + entrada("Nome", c + "nome", "", "text") + entrada("x de início (m)", c + "x", "Origin") + (lin ? "" : entrada("Comprimento l (m)", c + "l", "Length")) +
    (conc ? entrada("Largura b (m)", c + "b", "Width, na direção perpendicular ao desenho") + entrada("Distância y do eixo (m)", c + "y", "Distance from axes. Vazio: 0, centro no plano da seção.") : "") + entrada(conc ? "Força F (kN)" : lin ? "f (kN/m)" : q.tipo === "trapezoidal" ? "q1 (kPa)" : "q (kPa)", c + "q", "Magnitude") +
    (q.tipo === "trapezoidal" ? entrada("q2 (kPa)", c + "q2", "Magnitude no fim do trecho") : "") + entrada("Cota z (m)", c + "z", "Vazio: na superfície (on terrain).") + "</div></div>";
}
function blocoDreno(i, j, q) {
  const c = `etapas.${i}.drenos.${j}.`;
  return `<div class="sob"><button type="button" class="fechar" data-tirar="etapas.${i}.drenos.${j}" aria-label="remover área de drenos">×</button><div class="campos">` +
    entrada("Nome", c + "nome", "", "text") + escolha("Tipo de dreno", c + "tipo", { "": "escolha", ...cat.drenos }, "Drain parameters, Type") + escolha("Malha", c + "malha", { "": "escolha", ...cat.malhas }, "Placement", false) + entrada("Espaçamento b (m)", c + "b", "Drain distance") +
    entrada("x de início da área (m)", c + "x", "Area origin") + entrada("Comprimento da área (m)", c + "l", "Area length") + entrada("Comprimento vertical lp (m)", c + "lp", "Vertical length, medido a partir do topo") + entrada("Cota z do topo (m)", c + "z", "Vazio: na superfície desta etapa (on terrain).") +
    (q.tipo === "areia" ? entrada("Diâmetro d (m)", c + "d", "Drain diameter") : q.tipo ? entrada("Largura da fita bp (m)", c + "bp", "Plastic drain width") + entrada("Espessura da fita tp (mm)", c + "tp", "Plastic drain thickness") : "") + "</div></div>";
}
function mostrarEtapas() {
  const ad = caso.adensamento.ativo, n = caso.etapas.length;
  $("etapas").innerHTML = caso.etapas.map((e, i) => {
    const c = `etapas.${i}.`, a = e.aterro, f = a ? a.forma || "pontos" : "", fim = i === n - 1;
    return `<fieldset data-etapa="${i}"><legend>Etapa ${i + 2}</legend><button type="button" class="fechar" data-tirar="etapas.${i}" aria-label="remover etapa ${i + 2}"${n === 1 ? " disabled" : ""}>×</button><div class="campos">` + entrada("Nome", c + "nome", "", "text", "largo") + "</div>" +
      (!ad ? "" : fim ? '<p class="dica">Última etapa: recalque total, com o adensamento completo (Overall settlement).</p>' : '<div class="campos">' + entrada("Duração (dias)", c + "duracao", "Time duration of stage") +
        escolha("Aplicação da carga", c + "carga", { inicio: "toda no início da etapa", linear: "crescente ao longo da etapa" }, "Construction (load input)", false) + "</div>") +
      `<h2>Aterro <small>Embankment</small></h2><div class="figuras" data-aterro="${i}">${figura(ATERROS, f, true)}</div>` +
      (a ? '<div class="campos">' + escolha("Solo do aterro", c + "aterro.solo", Object.fromEntries([["", "escolha"], ...caso.solos_aterro.map((s) => [s.nome, s.nome])]), "", false) + (f === "pontos" ? entrada("Pontos x z (m)", c + "aterro.pontos", "As duas pontas tocam a superfície.", "text", "largo") :
        entrada("x do eixo (m)", c + "aterro.xc") + entrada("Largura da crista (m)", c + "aterro.crista") + entrada("Cota da crista z (m)", c + "aterro.cota") + entrada("Talude esquerdo 1 : n", c + "aterro.ne", "n na horizontal para 1 na vertical") + entrada("Talude direito 1 : n", c + "aterro.nd") +
        (f === "bermas" ? entrada("Cota da berma z (m)", c + "aterro.zb") + entrada("Largura da berma (m)", c + "aterro.lb") : "")) + "</div>" : "") +
      `<h2>Sobrecargas <small>Surcharge</small></h2>${(e.sobrecargas || []).map((q, j) => blocoCarga(i, j, q)).join("")}<button type="button" data-mais-carga="${i}">+ sobrecarga</button>` +
      (ad && !fim ? `<h2>Drenos verticais <small>Vertical drains</small></h2>${(e.drenos || []).map((q, j) => blocoDreno(i, j, q)).join("")}<button type="button" data-mais-dreno="${i}">+ área de drenos</button>` : "") +
      `<div class="campos">${entrada("Nível d'água nesta etapa (m)", c + "na", "Water. Vazio: igual ao da etapa anterior.", "text")}</div></fieldset>`;
  }).join("");
}
$("etapas").addEventListener("click", (e) => {
  const dren = e.target.closest("[data-mais-dreno]"), mais = e.target.closest("[data-mais-carga]"), fig = e.target.closest("[data-aterro] button");
  if (dren) { const l = caso.etapas[dren.dataset.maisDreno].drenos ??= []; l.push({ nome: `Drenos ${Number(dren.dataset.maisDreno) + 2}.${l.length + 1}`, tipo: "", malha: "" }); mostrarSolos(); }
  else if (mais) { const l = caso.etapas[mais.dataset.maisCarga].sobrecargas ??= []; l.push({ tipo: "strip", nome: `q${Number(mais.dataset.maisCarga) + 2}.${l.length + 1}` }); }
  else if (fig) {
    const i = Number(fig.closest("[data-aterro]").dataset.aterro), et = caso.etapas[i], id = fig.dataset.id;
    if (!id) delete et.aterro;
    else {
      const p = ultimo?.etapas[i + 1]?.aterros[0]?.pontos; et.aterro ??= { solo: caso.solos_aterro.length === 1 ? caso.solos_aterro[0].nome : "" };
      if (id === "pontos" && !et.aterro.pontos && p) et.aterro.pontos = textoPontos(p);
      et.aterro.forma = id;
    }
  } else return;
  mostrarEtapas(); mudou();
});
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-tirar]"); if (!b) return;
  const p = b.dataset.tirar.split("."), i = Number(p.pop()); pegar(p.join(".")).splice(i, 1); tudo(); mudou();
});
function tudo() {
  arrumar(); mostrarTerreno(); mostrarCamadas(); mostrarSolos(); mostrarAterros(); mostrarEtapas(); condicoes();
  $$("[data-c],[data-a]:not(.lista-camadas),[data-s],[data-u]").forEach((i) => { const v = pegar(caminho(i)); if (i.type === "checkbox") i.checked = !!v; else i.value = textoPontos(v); });
}
function arrumar() {                                       // com adensamento, a última etapa é sempre a do recalque total
  caso.etapas.forEach((e, i) => { e.final = !!caso.adensamento.ativo && i === caso.etapas.length - 1; });
}
function condicoes() {
  $("campo-percentual").hidden = caso.zona !== "percentual"; $("campos-adens").hidden = !caso.adensamento.ativo; $("dica-sec").textContent = caso.metodo === "nen" ? "O GEO5 calcula o secundário neste método (NEN, Buismann e Ladd), e a conferência o inclui." : "O GEO5 só calcula o secundário no método NEN. Neste método ele é só do cálculo manual (Cα·h·log t/tp), aparece separado e fica fora da conferência com o GEO5."; $("campos-sec").hidden = !caso.secundario.ativo;
}
function abrir(c) {
  caso = structuredClone(c); tUI = null;
  caso.camadas ??= [{ nome: "Camada 1" }]; caso.solos_aterro ??= []; caso.etapas ??= [{ nome: "Etapa 2" }];
  caso.adensamento = { ativo: false, topo: 1, base: 1, drenagem: "ambos", ...(caso.adensamento || {}) }; caso.secundario = { ativo: false, ...(caso.secundario || {}) }; caso.furos = { padrao: "exact", n: 20, refino: "0 0.1; 2 0.3; 5 0.5; 10 2; 30 10", ...(caso.furos || {}) };
  tudo(); mudou(); window.mostrarOtimizador?.();
}
document.addEventListener("input", (e) => {
  const el = e.target; if (!caso || el.dataset.cota) return;
  if (el.dataset.terreno) { terrenoUI()[el.dataset.terreno] = valor(el); gravarTerreno(); mudou(); return; }
  const c = caminho(el); if (!c) return;
  const antes = pegar(c), v = valor(el); por(c, v);
  if (/^etapas\.\d+\.aterro\.solo$|\.nome$/.test(c) === false || !el.hasAttribute("data-nomes")) { /* sem efeito em outros campos */ }
  else { if (c.startsWith("solos_aterro")) caso.etapas.forEach((t) => { if (t.aterro?.solo === antes) t.aterro.solo = v; }); }
  if (c === "x_min" || c === "x_max") gravarTerreno();
  if (c === "adensamento.topo" || c === "adensamento.base") por(c, Number(v));
  if (["metodo", "zona", "adensamento.ativo", "secundario.ativo"].includes(c) || el.tagName === "SELECT" && el.dataset.q) { arrumar(); condicoes(); mostrarSolos(); if (c === "adensamento.ativo") mostrarEtapas(); }
  else if (el.hasAttribute("data-refaz")) mostrarEtapas();
  mudou();
});
document.addEventListener("change", (e) => { if (e.target.hasAttribute?.("data-nomes")) { mostrarCamadas(); mostrarSolos(); mostrarEtapas(); } });
$("secao").addEventListener("change", (e) => {
  const id = e.target.dataset.cota; if (!id) return;
  const p = e.target.value.trim().split(/[\s;]+/).map((q) => Number(q.replace(",", "."))), par = /\.pontos\.\d+$/.test(id);
  if (!e.target.value.trim() || p.length !== (par ? 2 : 1) || !p.every(isFinite)) { e.target.blur(); secao(ultimo); return; }
  if (id.startsWith("terreno_ui.")) { terrenoUI()[id.slice(11)] = p[0]; gravarTerreno(); mostrarTerreno(); }
  else if (par) { const c = id.replace(/\.\d+$/, ""), l = pegar(c); if (!Array.isArray(l)) por(c, lerPontos(l)); por(id, p); mostrarEtapas(); }
  else {
    por(id, p[0]); if (id === "x_min" || id === "x_max") gravarTerreno();
    $$("#entrada input").forEach((i) => { if (caminho(i) === id) i.value = p[0]; });
  }
  mudou();
});
$("secao").addEventListener("keydown", (e) => { if (e.key === "Enter") e.target.dispatchEvent(new Event("change", { bubbles: true })); });
$("secao").addEventListener("focusin", (e) => { if (e.target.select) e.target.select(); });
let larg = 0;
new ResizeObserver(() => { const w = $("secao").clientWidth; if (w !== larg) { larg = w; if (ultimo) secao(ultimo); } }).observe($("secao"));

// ---------------------------------------------------------------- cálculo ao vivo
function mudou() { clearTimeout(relogio); relogio = setTimeout(atualizar, 350); }
async function atualizar() {
  const n = ++pedido;
  try {
    const m = await api("/api/croqui", { caso });
    if (n !== pedido) return;
    $("erro").hidden = true; Vista3D.desenhar($("v3d"), m); secao(m);
    $("veredito").textContent = "calculando"; $("veredito").className = "dica";
    const r = await api("/api/calcular", { caso });
    if (n === pedido) mostrarResultado(r);
  } catch (e) {
    if (n !== pedido) return;
    $("erro").hidden = false; $("erro").textContent = e.message; $("resultado").innerHTML = ""; $("veredito").textContent = "";
  }
}
const situacao = (b) => `<span class="${b ? "ok" : "nok"}">${b ? "atende" : "não atende"}</span>`;
function mostrarResultado(r) {
  const V = r.verificacoes.filter((v) => v.limite != null), fmt = (v, q) => v.un ? `${br(q, 1)} ${v.un}` : q ? `1/${br(1 / q, 0)}` : "0", E = r.etapas.slice(1), u = E.at(-1), F = r.furo, mm = (v) => v * 1000, sm = Math.max(...E.map((e) => mm(e.s_max)));
  $("veredito").textContent = !V.length ? "" : r.ok ? "atende aos limites" : "não atende aos limites"; $("veredito").className = r.ok ? "ok" : "nok";
  const pior = E.reduce((a, b) => b.s_max > a.s_max ? b : a), temU = E.some((e) => e.U != null);
  let h = `<p>Recalque máximo na última etapa: <b>${br(mm(u.s_max), 1)} mm</b> em x = ${br(u.x_max)} m. Zona de influência: ${br(u.zona_max)} m.</p>`;
  h += grafico({ curvas: E.map((e, i) => ({ nome: `Etapa ${e.n}: ${e.nome}`, x: r.xs, y: e.s.map(mm), cor: CORES[i % 8] })), xr: [r.xs[0], r.xs.at(-1)], yr: [Math.min(0, ...E.flatMap((e) => e.s.map(mm))), sm * 1.16 || 1], nx: "x (m)", ny: "recalque (mm)", ponto: { abaixo: true, x: pior.x_max, y: mm(pior.s_max), t: `${br(mm(pior.s_max), 1)} mm em x = ${br(pior.x_max)} m` } });
  h += `<table><tr><th>Etapa</th><th>recalque (mm)</th><th>em x (m)</th><th>zona (m)</th>${temU ? "<th>adensamento U</th>" : ""}</tr>${E.map((e) => `<tr><td>${e.n}: ${esc(e.nome)}</td><td>${br(mm(e.s_max), 1)}</td><td>${br(e.x_max)}</td><td>${br(e.zona_max)}</td>${temU ? `<td>${e.U == null ? "–" : br(e.U * 100, 1) + " %"}</td>` : ""}</tr>`).join("")}</table>`;
  if (V.length) h += `<table><tr><th>Limite do projeto</th><th>calculado</th><th>admissível</th><th></th></tr>${V.map((v) => `<tr><td>${esc(v.nome)}</td><td>${fmt(v, v.valor)}</td><td>${fmt(v, v.limite)}</td><td>${situacao(v.ok)}</td></tr>`).join("")}</table>`;
  if (F.p.length > 1) h += `<details><summary>Tensões no furo de maior recalque, x = ${br(F.x)} m</summary>` + grafico({ curvas: [{ nome: "σz: acréscimo da carga", x: F.sz, y: F.p, cor: CORES[0] }, { nome: caso.zona === "percentual" ? `${br(caso.percentual, 0)} % de σor` : "m · σor", x: F.lim, y: F.p, cor: CORES[1], tr: "6 4" }], xr: [0, Math.max(...F.sz, ...F.lim) * 1.05 || 1], yr: [0, F.p.at(-1)], nx: "tensão (kPa)", ny: "profundidade (m)", H: 260, ponto: { x: Math.max(...F.sz), y: F.p[F.sz.indexOf(Math.max(...F.sz))], t: `${br(Math.max(...F.sz), 1)} kPa` } }) + `<p class="dica">O solo deforma onde σz passa da linha tracejada, até ${br(F.zona)} m de profundidade.</p></details>`;
  if (E.some((e) => e.s_sec2 > 0)) h += `<p class="dica">Só cálculo manual, somado no quadro: secundário de ${E.filter((e) => e.s_sec2 > 0).map((e) => `${br(mm(e.s_sec2), 1)} mm na etapa ${e.n}`).join(", ")}. O GEO5 não o calcula neste método.</p>`;
  if (r.sob_pre.length) h += `<p class="dica">${r.sob_pre.map(([n, sp, so]) => `${esc(n)}: σp = ${br(sp, 1)} kPa é menor que a tensão inicial, que chega a ${br(so, 1)} kPa.`).join(" ")} O GEO5 soma recalque nesse trecho e vai dar mais que este cálculo. Divida a camada, com um σp para cada parte.</p>`;
  $("dica-tp").textContent = r.t95 ? `Com estes dados, 95 % do primário leva ${br(r.t95, 0)} dias.` : "";
  $("resultado").innerHTML = h; mostrarRuptura(r.taludes);
}

// ---------------------------------------------------------------- ruptura não drenada: leva ao app de taludes
function mostrarRuptura(t) {
  $("ruptura").hidden = !t; if (!t) return;
  $("ruptura").innerHTML = `<div class="vista-topo"><b>Falta verificar a ruptura do aterro</b><span class="dica">condição não drenada, com Su</span></div>
  <p>Este app calcula só o recalque. Em solo mole, a ruptura global costuma mandar logo depois de lançar o aterro, antes de a argila adensar. Calcule o fator de segurança no app de estabilidade de taludes com estes dados:</p>
  <table><tr><th>Camada</th><th>espessura (m)</th><th>γ (kN/m³)</th><th>γsat (kN/m³)</th><th>c' (kPa)</th><th>φ' (°)</th></tr>${t.camadas.map((q) => `<tr><td>${esc(q.nome)}</td><td>${q.h == null ? "até o fundo" : br(q.h)}</td><td>${br(q.gamma)}</td><td>${br(q.gamma_sat)}</td>${q.mole ? "<td><b>Su</b></td><td><b>0</b></td>" : "<td>c'</td><td>φ'</td>"}</tr>`).join("")}</table>
  <p>Altura H = ${br(t.H)} m, face 1V:${br(t.n)}H, fundo do modelo k_fundo = ${br(t.k_fundo, 1)}. O botão leva tudo isso preenchido, com o nível d'água. A resistência é sua: na argila mole, <b>Su no campo c', com 0 no campo φ'</b>, que já vai pronto (Su vem do ensaio de palheta ou do CPTu, já corrigida); nas outras camadas, c' e φ'.${t.sobrecarga ? " Este caso tem sobrecarga: digite lá o valor na crista." : ""}</p>
  <p>${cat.taludes ? '<button type="button" id="abrir-taludes" class="principal">Abrir o app de taludes</button> ' : ""}<a href="https://github.com/victortlacerda/estabilidade-taludes" target="_blank" rel="noopener">estabilidade-taludes no GitHub</a></p><p id="msg-taludes" class="dica"></p>`;
  if (cat.taludes) $("abrir-taludes").onclick = async () => { try { await api("/api/taludes", { caso }); $("msg-taludes").textContent = "Abrindo em outra aba do navegador, já com estes dados. Falta preencher lá c' e φ' de cada camada (na argila mole, só Su em c')" + (t.sobrecarga ? " e a sobrecarga na crista." : "."); } catch (e) { $("msg-taludes").textContent = e.message; } };
}

// ---------------------------------------------------------------- execução
async function rodar(geo5) {
  $("msg-rodar").textContent = ""; $("arquivos").innerHTML = $("comparacao").innerHTML = "";
  try { await api("/api/executar", { caso, geo5 }); acompanhar(); } catch (e) { $("msg-rodar").innerHTML = `<span class="nok">${esc(e.message)}</span>`; }
}
async function acompanhar() {
  const s = await api("/api/estado");
  [$("so-memoria"), $("com-geo5")].forEach((x) => { x.disabled = s.rodando; });
  $("log").hidden = !s.log.length; $("log").textContent = s.log.join("\n"); $("log").scrollTop = 1e9;
  if (s.rodando) { $("msg-rodar").textContent = "Rodando"; setTimeout(acompanhar, 1200); return; }
  if (s.erro) { $("msg-rodar").innerHTML = `<span class="nok">${esc(s.erro)}</span>`; return; }
  if (!s.resultado) return;
  const r = s.resultado, nomes = { pdf: "Memória em PDF", docx: "Memória em Word", html: "Memória no navegador" };
  $("msg-rodar").innerHTML = r.ok ? '<span class="ok">Cálculo pronto.</span>' : '<span class="nok">Cálculo pronto. O recalque passa de um dos limites do projeto.</span>';
  $("arquivos").innerHTML = "<p>" + ["pdf", "docx", "html"].filter((k) => r.arquivos[k]).map((k) => `<a href="${r.arquivos[k]}" target="_blank">${nomes[k]}</a>`).join(" · ") + `</p><p class="dica">Pasta: ${esc(r.pasta)}</p>`;
  if (r.comparacao) $("comparacao").innerHTML = `<h2>Este cálculo × GEO5: ${r.comparacao.confere ? '<span class="ok">confere</span>' : '<span class="nok">há diferença</span>'}</h2><table><tr><th>Resultado</th><th>este cálculo</th><th>GEO5</th><th>diferença</th></tr>` +
    r.comparacao.linhas.map((l) => `<tr><td>${esc(l.nome)}</td><td>${br(l.app, l.casas)}</td><td>${br(l.geo5, l.casas)}</td><td class="${l.ok ? "" : "nok"}">${br(l.dif, 1)} %</td></tr>`).join("") + `</table><p class="dica">${esc(r.comparacao.nota)}</p>`;
}
$("so-memoria").onclick = () => rodar(false); $("com-geo5").onclick = () => rodar(true);

// ---------------------------------------------------------------- abas, arquivos, início
$$("#abas button").forEach((b) => { b.onclick = () => { $$("#abas button").forEach((x) => x.classList.toggle("ativa", x === b)); $$(".aba").forEach((a) => { a.hidden = a.id !== "aba-" + b.dataset.aba; }); }; });
$("mais-camada").onclick = () => { caso.camadas.push({ nome: `Camada ${caso.camadas.length + 1}` }); tudo(); mudou(); };
$("mais-aterro").onclick = () => { caso.solos_aterro.push({ nome: `Aterro ${caso.solos_aterro.length + 1}` }); tudo(); mudou(); };
$("mais-etapa").onclick = () => { const n = caso.etapas.length; if (caso.adensamento.ativo) caso.etapas.splice(n - 1, 0, { nome: `Etapa ${n + 1}` }); else caso.etapas.push({ nome: `Etapa ${n + 2}` }); tudo(); mudou(); };
$("salvar").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(caso, null, 1)], { type: "application/json" })); a.download = (caso.nome || "recalque").replace(/[^\p{L}\d-]+/gu, "_") + ".json"; a.click(); };
$("abrir").onclick = () => $("arquivo").click();
$("arquivo").onchange = async (e) => { try { abrir(JSON.parse(await e.target.files[0].text())); } catch (err) { $("erro").hidden = false; $("erro").textContent = "Não consegui ler o arquivo: " + err.message; } e.target.value = ""; };
$("exemplo").onchange = () => abrir(exemplos[$("exemplo").value].caso);
(async () => {
  [cat, exemplos] = await Promise.all([api("/api/catalogo"), api("/api/exemplos")]);
  $("metodo").innerHTML = opcoes(cat.metodos); $("zona").innerHTML = opcoes(cat.zonas); $("drenagem").innerHTML = opcoes(cat.drenagem);
  $("exemplo").innerHTML = exemplos.map((x, i) => `<option value="${i}">${esc(x.caso.nome || x.nome)}</option>`).join("");
  abrir(exemplos[0].caso); acompanhar();
})();
