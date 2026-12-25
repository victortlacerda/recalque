// Parâmetros de cada camada: só aparecem os que o método escolhido usa. Nomes entre parênteses são os do GEO5.
"use strict";
const SO = {
  gamma: ["γ (kN/m³)", "Unit weight"], gamma_sat: ["γsat (kN/m³)", "Saturated unit weight. Usado abaixo do NA."], m: ["m: resistência estrutural", "Coeff. of structural strength. Parte de σor que não deforma o solo."],
  Eoed: ["Eoed (MPa)", "Oedometric modulus"], Edef: ["Edef (MPa)", "Deformation modulus"], nu: ["ν", "Poisson's ratio"], curva: ["Curva: σef (kPa) e ε; ...", "Oedometric curve. Ex.: 50 0.01; 100 0.017; 200 0.026"],
  C: ["C", "Compression constant (logaritmo natural)"], C10: ["C10", "Compression constant 10 (logaritmo decimal)"], Cc: ["Cc", "Compression index"], e0: ["e0", "Initial void ratio"], Cr: ["Cr", "Recompression index"],
  OCR: ["OCR", "Overconsolidation ratio. 1 = normalmente adensado."], sigma_p: ["σp (kPa)", "Preconsolidation pressure"], Ca: ["Cα", "Index of secondary compression"], Car: ["Cαr", "Overconsolidation index of secondary compression"],
  lam: ["λ", "Modified compression index"], M: ["MDMT (MPa)", "Constrained modulus"], mv: ["mv (1/MPa)", "Coefficient of volume compressibility"], m_j: ["m: módulo de Janbu", "Janbu modulus"], mr: ["mr: recompressão", "Janbu modulus of recompression"],
  j: ["j: expoente de tensão", "Stress exponent"], k: ["k (m/dia)", "Coefficient of permeability"], cv: ["cv (m²/dia)", "Coefficient of consolidation"], ch: ["ch (m²/dia)", "Adensamento horizontal, para os drenos. Vazio: igual ao cv."] };
const MODOS = { eoed_modo: ["Informar", [["Eoed", "Eoed"], ["Edef", "Edef e ν"], ["curva", "curva oedométrica"]]], c_modo: ["Informar", [["C", "C"], ["C10", "C10"]]], lam_modo: ["Informar", [["lam", "λ"], ["Cc", "Cc e e"]]],
  m_modo: ["Informar", [["M", "MDMT"], ["mv", "mv"]]], pre_modo: ["Pré-adensamento", [["OCR", "OCR"], ["sigma_p", "σp"]]], cv_modo: ["Adensamento", [["k", "permeabilidade k"], ["cv", "cv"]]], janbu: ["Tipo de solo de Janbu", null] };
function camposSolo(caso, s) {
  const l = ["gamma", "gamma_sat"], md = (k, p) => (s[k] ||= p, l.push(k), s[k]), m = caso.metodo;
  if (caso.zona === "estrutural") l.push("m");
  const pre = () => l.push(md("pre_modo", "OCR"));
  if (m === "eoed") { const t = md("eoed_modo", "Eoed"); l.push(...(t === "Edef" ? ["Edef", "nu"] : [t])); }
  else if (m === "C") l.push(md("c_modo", "C"));
  else if (m === "Cc") l.push("Cc", "e0");
  else if (m === "nen") { l.push("Cc", "e0", "Cr"); pre(); if (caso.secundario?.ativo) l.push("Ca", "Car"); }
  else if (m === "soft") l.push(...(md("lam_modo", "lam") === "lam" ? ["lam"] : ["Cc", "e0"]));
  else if (m === "dmt") l.push(md("m_modo", "M"));
  else if (m === "janbu") { const t = md("janbu", "sand"); l.push("m_j"); if (t === "cohesionless") l.push("j"); if (t.startsWith("oc_")) { l.push("mr"); pre(); } }
  if (caso.adensamento?.ativo) { const t = md("cv_modo", "k"); l.push(t); if (t === "k" && !(m === "eoed" && s.eoed_modo !== "curva")) l.push("Eoed"); if (caso.etapas.some((e) => e.drenos?.length)) l.push("ch"); }
  if (caso.secundario?.ativo && m !== "nen") l.push("Ca");
  return l;
}
function blocoSolo(caso, s, i, cat) {
  const f = document.createElement("fieldset");
  f.innerHTML = `<legend>${esc(s.nome || "Camada " + (i + 1))}</legend><div class="campos">` + camposSolo(caso, s).map((k) => {
    if (MODOS[k]) { const op = MODOS[k][1] || Object.entries(cat.janbu); return `<label>${MODOS[k][0]}<select data-q="${i}.${k}">${op.map(([v, t]) => `<option value="${v}"${s[k] === v ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`; }
    const v = Array.isArray(s[k]) ? s[k].map((q) => q.join(" ")).join("; ") : s[k] ?? "";
    return `<label${k === "curva" ? ' class="largo"' : ""}>${esc(SO[k][0])}<input data-q="${i}.${k}" type="${k === "curva" ? "text" : "number"}" step="any" value="${esc(v)}"><span class="dica">${esc(SO[k][1])}</span></label>`;
  }).join("") + "</div>";
  return f;
}
