"use strict";
// Aba opcional do otimizador: só lê e grava caso.otimizador; sem ela o app funciona igual.
(() => {
  const NOMES = { economica: "Mais econômica", equilibrada: "Equilibrada", conservadora: "Mais conservadora", menor_sobrecarga: "Menor sobrecarga", menos_dreno: "Menos dreno" };
  const MOTIVO = { economica: "menor custo com os seus preços", equilibrada: "mais perto do menor custo e da maior folga ao mesmo tempo", conservadora: "maior folga no residual e no prazo", menor_sobrecarga: "menor altura que atende, a melhor para a ruptura", menos_dreno: "menor consumo de dreno" };
  const el = $("aba-otimizador");
  let res = null, vez = 0;
  const pc = (v) => `${br(v * 100, 1)} %`;

  function mostrar() {
    res = null; vez++;
    const trio = (k, nome, dica) => `<tr><td>${nome}<span class="dica"> ${dica}</span></td>${["min", "max", "passo"].map((x) => `<td><input data-p="otimizador.${k}_${x}" type="number" step="any" min="0" aria-label="${nome}, ${x}" value="${esc(pegar(`otimizador.${k}_${x}`) ?? "")}"></td>`).join("")}</tr>`;
    const marca = (k, t) => `<label class="linha"><input type="checkbox" data-p="otimizador.${k}"${pegar("otimizador." + k) ? " checked" : ""}> ${t}</label>`;
    el.innerHTML = `<h2>Otimizador</h2>
      <p class="dica">Opcional. Procura drenos e sobrecarga temporária que cumprem o prazo com o recalque residual que você aceita. Usa só o cálculo manual e não abre o GEO5. Precisa do recalque no tempo, na aba Configurações.</p>
      <h2>O que cumprir</h2><div class="campos">
      ${entrada("Prazo (dias)", "otimizador.prazo", "Do início da primeira carga até a entrega. A sobrecarga temporária sai nesse dia.")}
      ${entrada("Recalque residual aceito (mm)", "otimizador.residual", "O que ainda pode recalcar depois do prazo, com o secundário até ts, no ponto em que sobra mais.")}</div>
      <h2>Faixas</h2><p class="dica">Linha vazia: a medida fica como está no caso. A sobrecarga vazia fica zero.</p>
      <div class="rolar"><table><tr><th>Medida (m)</th><th>mínimo</th><th>máximo</th><th>passo</th></tr>
      ${trio("b", "Espaçamento dos drenos b", "Drain spacing")}${trio("lp", "Comprimento dos drenos lp", "Vertical length")}${trio("hs", "Altura da sobrecarga temporária", "aterro a mais sobre a crista, com os mesmos taludes e solo")}</table></div>
      <h2>Preços</h2><p class="dica">Opcionais, mas sem eles não há opção mais econômica nem equilibrada: só dá para comparar o consumo.</p><div class="campos">
      ${entrada("Dreno cravado (R$/m)", "otimizador.preco_dreno")}${entrada("Sobrecarga: pôr e retirar (R$/m³)", "otimizador.preco_sobrecarga")}</div>
      <h2>Opções</h2>
      ${marca("desconta_secundario", "Descontar do secundário o recalque a mais que a sobrecarga causa")}
      <p class="dica">Desmarcado é a favor da segurança: a sobrecarga só adianta o primário, e o secundário inteiro entra no residual.</p>
      ${marca("na_memoria", "Incluir esta comparação na memória de cálculo")}
      <p><button type="button" id="otimizar" class="principal">Procurar opções</button> <span id="msg-otim"></span></p><div id="opcoes-otim"></div>`;
    $("otimizar").onclick = procurar;
  }

  async function procurar() {
    const n = ++vez;
    $("otimizar").disabled = true; $("msg-otim").textContent = "Calculando"; $("opcoes-otim").innerHTML = "";
    try {
      const r = await api("/api/otimizar", { caso });
      if (n !== vez) return;
      res = r; resultado();
    } catch (e) { if (n === vez) $("msg-otim").innerHTML = `<span class="nok">${esc(e.message)}</span>`; } finally { $("otimizar").disabled = false; }
  }

  function resultado() {
    const r = res, E = Object.entries(r.escolhas), alvo = $("opcoes-otim");
    $("msg-otim").textContent = `${r.passam} de ${r.combinacoes} combinações atendem.` + (r.invalidas ? ` ${r.invalidas} não cabem na geometria.` : "");
    if (!E.length) {
      const q = r.mais_perto;
      alvo.innerHTML = `<p class="nok">Nenhuma combinação atende.</p><p>A que chega mais perto deixa ${br(q.residual, 1)} mm, para ${br(r.limite, 1)} mm aceitos${r.drenos ? `, com b = ${br(q.b)} m, lp = ${br(q.lp)} m` : ","} e sobrecarga de ${br(q.hs)} m.${!r.desconta && r.secundario > r.limite ? ` Só o secundário vale até ${br(r.secundario, 1)} mm, mais do que o residual aceito: drenos e sobrecarga não o reduzem com a opção de desconto desmarcada.` : ""}</p>`;
      return;
    }
    const lin = (nome, f) => `<tr><td>${nome}</td>${E.map(([k, q]) => `<td>${f(q, k)}</td>`).join("")}</tr>`;
    let h = `<div class="rolar"><table><tr><th></th>${E.map(([k]) => `<th>${NOMES[k]}</th>`).join("")}</tr>` + lin("Por que", (q, k) => `<span class="dica">${MOTIVO[k]}</span>`)
      + (r.drenos ? lin("Espaçamento b (m)", (q) => br(q.b)) + lin("Comprimento lp (m)", (q) => br(q.lp)) : "") + lin("Sobrecarga temporária (m)", (q) => br(q.hs))
      + (r.altura ? lin("Altura total na fase de carga (m)", (q) => `<span class="${q.hs > 0 ? "nok" : ""}">${br(q.altura)}</span>`) : "")
      + lin("Dreno (m por m de aterro)", (q) => br(q.dreno_m, 1)) + lin("Sobrecarga (m³ por m de aterro)", (q) => br(q.sobrecarga_m3, 1)) + (E[0][1].custo != null ? lin("Custo (R$ por m de aterro)", (q) => br(q.custo, 0)) : "")
      + lin("Recalque residual (mm)", (q) => br(q.residual, 1)) + lin("Folga no residual", (q) => pc(q.folga_residual)) + lin("Dias para atender", (q) => br(q.dias, 0)) + lin("Folga no prazo", (q) => pc(q.folga_prazo)) + lin("Adensamento U no prazo", (q) => pc(q.U))
      + lin("", (q, k) => (r.drenos ? `<button type="button" data-usar="${k}">Usar estes drenos</button> ` : "") + (cat.taludes && r.altura ? `<button type="button" data-ruptura="${k}">Verificar a ruptura</button>` : "")) + "</table></div>";
    const comHs = E.filter(([, q]) => q.hs > 0);
    if (comHs.length) h += `<p class="erro">A sobrecarga piora a ruptura não drenada do aterro. A altura passa de ${br(r.altura)} m para até ${br(Math.max(...comHs.map(([, q]) => q.altura)))} m, com a argila ainda sem ganho de resistência. Verifique a ruptura com essa altura antes de escolher.</p>`;
    const cs = E.map(([k], i) => ({ nome: NOMES[k], x: r.curvas[k].t, y: r.curvas[k].r, cor: CORES[i] })), xr = [cs[0].x[0], cs[0].x.at(-1)], q0 = E[0][1];
    cs.push({ nome: `residual aceito, ${br(r.limite, 1)} mm`, x: xr, y: [r.limite, r.limite], cor: "#555", tr: "6 4" });
    h += `<h2>Residual conforme o dia da retirada</h2>` + grafico({ curvas: cs, xr, yr: [0, Math.max(...cs.flatMap((c) => c.y)) * 1.05], nx: "dia da retirada ou da entrega", ny: "residual (mm)", ponto: { x: r.prazo, y: q0.residual, t: `${br(q0.residual, 1)} mm no prazo` } });
    if (r.faltam_precos.length) h += `<p class="dica">Informe ${r.faltam_precos.map((k) => k === "preco_dreno" ? "o preço do dreno" : "o preço da sobrecarga").join(" e ")} para sair a mais econômica e a equilibrada.</p>`;
    h += `<p class="dica">A folga é 1 menos o calculado sobre o limite. O custo não inclui mobilização nem o colchão drenante. O U é o grau médio da camada; no meio dela o adensamento atrasa, mais ainda sem drenos. A subida do terreno na retirada não é calculada.</p>`;
    h += `<details><summary>${r.aprovadas.length < r.passam ? `As ${r.aprovadas.length} primeiras das ${r.passam} que atendem` : `Todas as ${r.passam} que atendem`}</summary><div class="rolar"><table><tr>${r.drenos ? "<th>b (m)</th><th>lp (m)</th>" : ""}<th>sobrecarga (m)</th><th>dreno (m/m)</th><th>sobrecarga (m³/m)</th>${q0.custo != null ? "<th>custo (R$/m)</th>" : ""}<th>residual (mm)</th><th>dias</th></tr>`
      + r.aprovadas.map((q) => `<tr>${r.drenos ? `<td>${br(q.b)}</td><td>${br(q.lp)}</td>` : ""}<td>${br(q.hs)}</td><td>${br(q.dreno_m, 1)}</td><td>${br(q.sobrecarga_m3, 1)}</td>${q0.custo != null ? `<td>${br(q.custo, 0)}</td>` : ""}<td>${br(q.residual, 1)}</td><td>${br(q.dias, 0)}</td></tr>`).join("") + "</table></div></details>";
    alvo.innerHTML = h;
  }

  el.addEventListener("click", async (ev) => {
    const u = ev.target.dataset.usar, t = ev.target.dataset.ruptura;
    if (!res || !(u || t)) return;
    const q = res.escolhas[u || t];
    if (u) {
      for (const e of caso.etapas) for (const d of e.drenos || []) { d.b = q.b; d.lp = q.lp; }
      mostrarEtapas(); mudou();
      $("msg-otim").textContent = `O caso agora usa b = ${br(q.b)} m e lp = ${br(q.lp)} m.` + (q.hs > 0 ? ` A sobrecarga de ${br(q.hs)} m não entra no caso, que calcula só a carga permanente.` : "");
    } else {
      try { await api("/api/taludes", { caso, sobrecarga_temporaria: q.hs || null }); $("msg-otim").textContent = `Abrindo o app de taludes em outra aba, com ${br(q.altura)} m de altura. Falta preencher lá c' e φ' (na argila mole, só Su em c').`; }
      catch (e) { $("msg-otim").innerHTML = `<span class="nok">${esc(e.message)}</span>`; }
    }
  });
  document.addEventListener("input", (ev) => {            // resultado velho não fica na tela depois de mudar um dado
    if (/\.na_memoria$/.test(ev.target.dataset?.p || "") || !(res || $("otimizar")?.disabled)) return;
    res = null; vez++; $("opcoes-otim").innerHTML = ""; $("msg-otim").textContent = "Os dados mudaram. Procure de novo.";
  });
  window.mostrarOtimizador = mostrar;
  if (caso) mostrar();
})();
