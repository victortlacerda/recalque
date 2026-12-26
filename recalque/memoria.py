"""Memória de cálculo do recalque (ABNT): entradas, tensões, zona de influência, recalque passo a passo, adensamento e GEO5."""
from __future__ import annotations

import math
import time
from pathlib import Path

from .calculo import GAMA_W, camadas_sob_pre, cv_medio, dados_talude
from .caso import DRENAGEM, DRENOS, MALHAS, JANBU, METODOS, SOBRECARGAS, ZONAS
from .croquis import br
from .documento import Documento, para_docx, para_html, para_latex, para_pdf

REFS = [
    "BOUSSINESQ, J. **Application des potentiels à l'étude de l'équilibre et du mouvement des solides élastiques**. Paris: Gauthier-Villars, 1885.",
    "DAS, B. M. **Advanced soil mechanics**. 3. ed. London: Taylor & Francis, 2008.",
    "FINE SPOL. S R. O. **GEO5 2024**: online help. Praha: Fine, 2024. Disponível em: https://www.finesoftware.eu/help/geo5/en/."]
REF_HAN = "HAN, J. **Principles and practice of ground improvement**. Hoboken: Wiley, 2015."
REF_METODO = {
    "nen": "NEDERLANDS NORMALISATIE-INSTITUUT. **NEN 6740**: geotechniek, TGB 1990, basiseisen en belastingen. Delft: NNI, 1991.",
    "janbu": "JANBU, N. Soil compressibility as determined by oedometer and triaxial tests. In: EUROPEAN CONFERENCE ON SOIL MECHANICS AND FOUNDATION ENGINEERING, 3., 1963, Wiesbaden. **Proceedings** [...]. Essen: DGEG, 1963. v. 1, p. 19-25.",
    "soft": "BURLAND, J. B. The yielding and dilation of clay (correspondence). **Géotechnique**, London, v. 15, n. 2, p. 211-214, 1965.",
    "dmt": "MARCHETTI, S. et al. **The flat dilatometer test (DMT) in soil investigations**: a report by the ISSMGE Committee TC16. L'Aquila: University of L'Aquila, 2001."}


def pot(v, casas=2, tex=False):
    """Número em potência de dez, com vírgula: 1,00·10⁻³."""
    m, e = f"{v:.{casas}e}".split("e")
    if tex:
        return m.replace(".", "{,}") + rf"\cdot 10^{{{int(e)}}}"
    return m.replace(".", ",") + "·10" + str(int(e)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))


def tx(v, casas=2):
    return f"{v:.{casas}f}".replace(".", "{,}")


def ok(b):
    return "sem limite informado" if b is None else "atende" if b else "não atende"


def valor_ver(v, x):
    if x is None:
        return "–"
    if v["id"] == "dist":
        return "1/" + br(1 / x, 0) if x > 0 else "0"
    return br(x, 1) + " " + v["un"]


def eq_metodo(metodo, s):
    if metodo == "eoed":
        return r"s_i=\frac{\Delta\sigma_i\,h_i}{E_{oed,i}}"
    if metodo == "C":
        return r"s_i=\frac{h_i}{C_i}\,\ln\frac{\sigma_{or,i}+\Delta\sigma_i}{\sigma_{or,i}}"
    if metodo == "Cc":
        return r"s_i=\frac{C_c\,h_i}{1+e_0}\,\log\frac{\sigma_{or,i}+\Delta\sigma_i}{\sigma_{or,i}}"
    if metodo == "nen":
        return r"s_i=\frac{C_r\,h_i}{1+e_0}\,\log\frac{\sigma_p}{\sigma_{or,i}}+\frac{C_c\,h_i}{1+e_0}\,\log\frac{\sigma_{or,i}+\Delta\sigma_i}{\sigma_p}"
    if metodo == "soft":
        return r"s_i=\lambda_i\,h_i\,\ln\frac{\sigma_{or,i}+\Delta\sigma_i}{\sigma_{or,i}}"
    if metodo == "dmt":
        return r"s_i=\frac{\Delta\sigma_i\,h_i}{M_{DMT,i}}"
    t = s["janbu"]
    if t == "cohesionless":
        return r"s_i=\frac{h_i}{m\,j}\left[\left(\frac{\sigma_{or,i}+\Delta\sigma_i}{100}\right)^j-\left(\frac{\sigma_{or,i}}{100}\right)^j\right]"
    if t == "coarse":
        return r"s_i=\frac{h_i}{100\,m}\,\Delta\sigma_i"
    if t == "sand":
        return r"s_i=\frac{h_i}{5\,m}\left(\sqrt{\sigma_{or,i}+\Delta\sigma_i}-\sqrt{\sigma_{or,i}}\right)"
    if t == "oc_sand":
        return r"s_i=\frac{h_i}{5\,m_r}\left(\sqrt{\sigma_p}-\sqrt{\sigma_{or,i}}\right)+\frac{h_i}{5\,m}\left(\sqrt{\sigma_{or,i}+\Delta\sigma_i}-\sqrt{\sigma_p}\right)"
    if t == "cohesive":
        return r"s_i=\frac{h_i}{m}\,\ln\frac{\sigma_{or,i}+\Delta\sigma_i}{\sigma_{or,i}}"
    return r"s_i=\frac{h_i}{m_r}\,\ln\frac{\sigma_p}{\sigma_{or,i}}+\frac{h_i}{m}\,\ln\frac{\sigma_{or,i}+\Delta\sigma_i}{\sigma_p}"


def conta(metodo, s, so, dz, h):
    """A mesma equação com os números de uma fatia (só a parcela que vale nela)."""
    a, b, hh = tx(so), tx(so + dz), tx(h, 3)
    sp = s.get("sigma_p") or (s.get("OCR") or 1) * so
    if metodo == "eoed":
        return rf"\frac{{{tx(dz)}\cdot{hh}}}{{{tx(s['Eoed'], 0)}}}" if not s.get("curva") else rf"\varepsilon({b})\,h-\varepsilon({a})\,h"
    if metodo == "C":
        return rf"\frac{{{hh}}}{{{tx(s['C'])}}}\,\ln\frac{{{b}}}{{{a}}}"
    if metodo in ("Cc", "nen"):
        k = lambda nome, x, y: rf"\frac{{{tx(s[nome], 3)}\cdot{hh}}}{{1+{tx(s['e0'])}}}\,\log\frac{{{tx(y)}}}{{{tx(x)}}}"   # noqa: E731
        if metodo == "Cc" or sp <= so:
            return k("Cc", so, so + dz)
        return k("Cr", so, so + dz) if so + dz <= sp else k("Cr", so, sp) + "+" + k("Cc", sp, so + dz)
    if metodo == "soft":
        return rf"{tx(s['lam'], 4)}\cdot{hh}\,\ln\frac{{{b}}}{{{a}}}"
    if metodo == "dmt":
        return rf"\frac{{{tx(dz)}\cdot{hh}}}{{{tx(s['M'], 0)}}}"
    return ""


def props(c, s):
    """Colunas do quadro de solos que o método usa: (rótulo, valor)."""
    m, out = c["metodo"], []
    if m == "eoed":
        if s.get("curva"):
            out.append(("Eoed", "curva"))
        else:
            if "Edef" in s:
                out += [("Edef (MPa)", br(s["Edef"] / 1000)), ("ν", br(s["nu"]))]
            out.append(("Eoed (MPa)", br(s["Eoed"] / 1000)))
    elif m == "C":
        out.append(("C", br(s["C"])))
    elif m in ("Cc", "nen"):
        out += [("Cc", br(s["Cc"], 3)), ("e0", br(s["e0"]))]
        if m == "nen":
            out += [("Cr", br(s["Cr"], 3)), ("σp ou OCR", br(s["sigma_p"], 1) + " kPa" if s.get("sigma_p") else "OCR " + br(s["OCR"]))]
            if c["secundario"]:
                out += [("Cα", br(s["Ca"], 4)), ("Cαr", br(s["Car"], 4))]
    elif m == "soft":
        out.append(("λ", br(s["lam"], 4)))
    elif m == "dmt":
        out.append(("MDMT (MPa)", br(s["M"] / 1000)))
    elif m == "janbu":
        out += [("Tipo", JANBU[s["janbu"]]), ("m", br(s["m_j"], 1)), ("mr", br(s["mr"], 1) if "mr" in s else "–"), ("j", br(s["j"]) if "j" in s else "–"),
                ("σp ou OCR", br(s["sigma_p"], 1) + " kPa" if s.get("sigma_p") else "OCR " + br(s["OCR"]) if s.get("OCR") else "–")]
    if c["zona"] == "estrutural":
        out.append(("m estrutural", br(s["m"])))
    if c["adensar"]:
        out.append(("cv (m²/dia)", pot(s["cv"])))
        if any(e["drenos"] for e in c["etapas"]):
            out.append(("ch (m²/dia)", pot(s["ch"])))
    if c["secundario"] and m != "nen":
        out.append(("Cα", br(s["Ca"], 4)))
    return out


def _fatias_quadro(f, e):
    """Fatias agrupadas para o quadro não passar de umas 30 linhas; as somas são as do cálculo completo."""
    n = int((e["dz"] > 0).nonzero()[0].max()) + 1 if (e["dz"] > 0).any() else 0
    passo = max(1, math.ceil(n / 30))
    lin, ac = [], 0.0
    for i in range(0, n, passo):
        g = slice(i, min(i + passo, n))
        ds = float(((e["eps"] + e["sec"])[g] * f["h"][g]).sum()) * 1000
        ac += ds
        k = (g.start + g.stop - 1) // 2
        lin.append([f"{g.start + 1}" + (f" a {g.stop}" if g.stop - g.start > 1 else ""), br(float(f["d"][g.start])) + " a " + br(float(f["d"][g.stop])),
                    br(float(f["so"][k])), br(float(e["sz"][k])), br(float(f["lim"][k])), br(float(e["dz"][k])), br(ds, 3), br(ac, 2)])
    return lin


def documento(c, r, figs, geo=None, comp=None, otim=None, pasta=None):
    d = Documento("Memória de cálculo de recalque do terreno", c["nome"], {"autor": c["autor"], "obra": c["obra"], "data": time.strftime("%d/%m/%Y"), "natureza": c["nome"]})
    ult = r["etapas"][-1]
    f = r["furos"][ult["k_max"]]
    e = f["etapas"][-1]
    # ------------------------------------------------------------ 1
    d.h(1, "Objetivo e resultado")
    d.p("Esta memória calcula o recalque vertical do terreno causado pelo aterro e pelas sobrecargas, etapa por etapa. "
        f"O maior recalque é de **{br(ult['s_max'] * 1000, 1)} mm**, em x = {br(ult['x_max'])} m, e a zona de influência chega a {br(ult['zona_max'])} m abaixo do terreno.")
    d.tab(["Verificação", "Calculado", "Limite", "Resultado"], [[v["nome"], valor_ver(v, v["valor"]), valor_ver(v, v["limite"]), ok(v["ok"])] for v in r["verificacoes"]], titulo="Resumo das verificações")
    d.tab(["Etapa", "Descrição", "Recalque máximo (mm)", "x (m)", "Zona de influência (m)"] + (["U (%)"] if c["adensamento"] else []),
          [[str(q["n"]), q["nome"], br(q["s_max"] * 1000, 1), br(q["x_max"]) if q["s_max"] else "–", br(q["zona_max"])]
           + ([br(q["U"] * 100, 1) if q["U"] is not None else "–"] if c["adensamento"] else []) for q in r["etapas"]], titulo="Recalque por etapa")
    # ------------------------------------------------------------ 2
    d.h(1, "Dados de entrada")
    d.h(2, "Geometria")
    d.img(figs["secao"], "Seção do modelo, cotas em metros")
    d.img(figs["3d"], "Vista tridimensional do modelo")
    d.p(f"O modelo vai de x = {br(c['x_min'])} m a x = {br(c['x_max'])} m. "
        + (f"O nível d'água inicial está em z = {br(c['na'][0][1])} m. " if c["na"] and len({p[1] for p in c["na"]}) == 1 else "O nível d'água segue a linha do desenho. " if c["na"] else "Não há nível d'água. ")
        + (f"A base incompressível está em z = {br(c['incompressivel'][0][1])} m; abaixo dela não há deformação." if c["incompressivel"] else "Não há base incompressível: a profundidade é limitada só pela zona de influência."))
    d.h(2, "Solos")
    col = []
    for s in c["camadas"]:
        for k, _ in props(c, s):
            if k not in col:
                col.append(k)
    d.tab(["Camada", "γ (kN/m³)", "γsat (kN/m³)"] + col, [[s["nome"], br(s["gamma"]), br(s["gamma_sat"])] + [dict(props(c, s)).get(k, "–") for k in col] for s in c["camadas"]], titulo="Parâmetros das camadas")
    if any("Edef" in s for s in c["camadas"]):
        d.p("O módulo oedométrico vem do módulo de deformação:")
        d.eq(r"E_{oed}=\frac{E_{def}}{\beta}\qquad \beta=1-\frac{2\nu^2}{1-\nu}")
    d.h(2, "Etapas e cargas")
    lin = []
    for q in c["etapas"]:
        t = [f"aterro com o solo {c['solos_aterro'][a['solo']]['nome']}, γ = {br(c['solos_aterro'][a['solo']]['gamma'])} kN/m³, pontos " + "; ".join(f"({br(x)}; {br(z)})" for x, z in a["pontos"]) for a in q["aterros"]]
        for s in q["sobrecargas"]:
            un = {"concentrated": "kN", "line": "kN/m"}.get(s["tipo"], "kPa")
            t.append(f"{s['nome']}, {SOBRECARGAS[s['tipo']]}: {br(s['q'])}" + (f" a {br(s['q2'])}" if "q2" in s else "") + f" {un}, x = {br(s['x'])}" + (f" a {br(s['x'] + s['l'])}" if "l" in s else "") + " m" + (f", b = {br(s['b'])} m" if "b" in s else ""))
        for s in q["drenos"]:
            t.append(f"{s['nome']}, {DRENOS[s['tipo']]}, malha {MALHAS[s['malha']]}, b = {br(s['b'])} m, lp = {br(s['lp'])} m, x = {br(s['x'])} a {br(s['x'] + s['l'])} m, "
                     + (f"d = {br(s['d'], 3)} m" if "d" in s else f"fita de {br(s['bp'] * 100, 1)} cm por {br(s['tp'] * 1000, 1)} mm"))
        lin.append([str(q["n"]), q["nome"], "; ".join(t) or "sem carga nova"] + ([br(q["duracao"], 0) + " dias" if q["duracao"] else "–", ("rampa linear" if q["carga"] == "linear" else "no início") if q["n"] > 1 and not q["final"] else "–"] if c["adensar"] else []))
    d.tab(["Etapa", "Descrição", "Cargas novas"] + (["Duração", "Aplicação"] if c["adensar"] else []), lin, titulo="Etapas de construção")
    # ------------------------------------------------------------ 3
    d.h(1, "Método de cálculo")
    d.p(f"Método: {METODOS[c['metodo']]}. Zona de influência: {ZONAS[c['zona']]}. As hipóteses são as do GEO5 Settlement (FINE, 2024).")
    d.lista([f"o terreno é cortado em {len(r['furos'])} furos de cálculo: {c['furos']['n']} vãos iguais, mais os pontos do terreno, do aterro e das cargas;",
             "cada furo é dividido em fatias, com espessura máxima de " + ", ".join(f"{br(b)} m a partir de {br(a, 0)} m" for a, b in c["furos"]["refino"]) + ";",
             "o aterro é uma carga sobre o terreno: o recalque próprio do aterro não entra;",
             f"o peso específico da água é {br(GAMA_W, 0)} kN/m³, o valor do GEO5."])
    d.h(2, "Tensão geostática")
    d.eq(r"\sigma_{or}=\sum\gamma_i\,h_i\qquad \gamma_i=\gamma_{sat}-\gamma_w\ \mathrm{abaixo\ do\ NA}")
    d.h(2, "Acréscimo de tensão")
    d.p("O acréscimo vem da teoria da elasticidade (BOUSSINESQ, 1885; DAS, 2008). Uma faixa infinita com carga q, vista do ponto sob os ângulos θ1 e θ2 com a vertical, produz:")
    d.eq(r"\sigma_z=\frac{q}{\pi}\left[(\theta_2-\theta_1)+\frac{\sin 2\theta_2-\sin 2\theta_1}{2}\right]")
    d.p("Os trechos inclinados do aterro e as cargas trapezoidais são divididos em dez faixas de carga uniforme.")
    if any(s["tipo"] == "concentrated" for q in c["etapas"] for s in q["sobrecargas"]):
        d.p("A força F se espalha por igual na área l × b, com tensão F/(l·b), e σz sai da solução de Newmark para o canto do retângulo, somada nos quatro cantos.")
    if any(s["tipo"] == "line" for q in c["etapas"] for s in q["sobrecargas"]):
        d.p("Carga em linha f, a uma distância R do ponto:")
        d.eq(r"\sigma_z=\frac{2\,f\,z^3}{\pi\,R^4}")
    d.h(2, "Zona de influência")
    if c["zona"] == "estrutural":
        d.p("O solo só se deforma onde o acréscimo passa da resistência estrutural, e só o excesso comprime a fatia:")
        d.eq(r"\Delta\sigma_i=\sigma_{z,i}-m\,\sigma_{or,i}\geq 0")
    else:
        d.p(f"O solo se deforma onde o acréscimo passa de {br(c['percentual'], 1)} % da tensão geostática:")
        d.eq(rf"\sigma_{{z,i}}\geq {tx(c['percentual'] / 100, 3)}\,\sigma_{{or,i}}\qquad \Delta\sigma_i=\sigma_{{z,i}}")
    d.h(2, "Recalque")
    tipos = []
    for s in c["camadas"]:
        q = eq_metodo(c["metodo"], s)
        if q not in tipos:
            tipos.append(q)
    for q in tipos:
        d.eq(q)
    if c["metodo"] == "nen":
        d.p("Se a tensão final não passa de σp, vale só a parcela com Cr até a tensão final; em solo normalmente adensado, só a parcela com Cc.")
        for nome, sp, som in camadas_sob_pre(c, r):
            d.p(f"Na camada {nome}, σp = {br(sp, 1)} kPa é menor que a tensão inicial, que chega a {br(som, 1)} kPa. Este cálculo trata esse trecho como normalmente adensado; o GEO5 soma recalque nele. Dividir a camada, com um σp para cada parte, evita a diferença.")
        if c["secundario"]:
            d.p(f"O recalque secundário é somado com tp = {br(c['secundario']['tp'], 0)} e ts = {br(c['secundario']['ts'], 0)}, na mesma unidade de tempo:")
            d.eq(r"s_{i,d}=C_\alpha\,h_i\,\log\frac{t_s}{t_p}")
            if c["adensamento"]:
                d.p("Nas etapas com tempo menor que ts entra só a parte já ocorrida, log(t/tp)/log(ts/tp); antes de tp ela é zero.")
    d.eq(r"s=\sum s_i")
    # ------------------------------------------------------------ 4
    d.h(1, "Cálculo no furo de maior recalque")
    d.p(f"Furo em x = {br(f['x'])} m, terreno em z = {br(f['zt'])} m, com todas as cargas aplicadas.")
    d.img(figs["tensoes"], f"Tensões verticais no furo x = {br(f['x'])} m")
    at = (e["dz"] > 0).nonzero()[0]
    if len(at):
        i = int(at[len(at) // 2])
        s = c["camadas"][int(f["cam"][i])]
        d.p(f"Exemplo com a fatia {i + 1}, de {br(float(f['d'][i]))} a {br(float(f['d'][i + 1]))} m, camada {s['nome']}:")
        d.eq(rf"\sigma_{{or}}={tx(float(f['so'][i]))}\ kPa\qquad \sigma_z={tx(float(e['sz'][i]))}\ kPa\qquad \Delta\sigma={tx(float(e['dz'][i]))}\ kPa")
        q = conta(c["metodo"], s, float(f["so"][i]), float(e["dz"][i]), float(f["h"][i]))
        d.eq(rf"s_i={q + '=' if q else ''}{tx(float(e['eps'][i] * f['h'][i]) * 1000, 3)}\ mm")
        d.tab(["Fatia", "Profundidade (m)", "σor (kPa)", "σz (kPa)", "Limite (kPa)", "Δσ (kPa)", "s (mm)", "Soma (mm)"], _fatias_quadro(f, e),
              "Fatias vizinhas foram agrupadas para caber na página: as tensões são da fatia do meio e o recalque é a soma do grupo.", f"Fatias do furo x = {br(f['x'])} m")
        por = []
        for k, s in enumerate(c["camadas"]):
            v = float(((e["eps"] + e["sec"]) * f["h"])[f["cam"] == k].sum()) * 1000
            por.append([s["nome"], br(v, 1), br(100 * v / (e["s_final"] * 1000), 1) + " %" if e["s_final"] else "–"])
        d.tab(["Camada", "Recalque (mm)", "Parte do total"], por, titulo="Recalque por camada no furo")
    # ------------------------------------------------------------ 5
    if c["adensamento"]:
        a = c["adensamento"]
        cv, H = cv_medio(c, f["x"])
        hd = H / 2 if a["drenagem"] == "ambos" else H
        d.h(1, "Adensamento no tempo")
        w0 = f["tempo"]
        d.p(f"Adensam as camadas {', '.join(s['nome'] for s in c['camadas'][a['topo']:a['base']])}; a água sai {DRENAGEM[a['drenagem']]}. As outras camadas recalcam assim que a carga entra.")
        d.eq(r"c_v=\frac{k\,E_{oed}}{\gamma_w}\qquad T_v=\frac{c_v\,t}{H_d^2}\qquad T_c=\frac{c_v\,t_c}{H_d^2}\qquad M=(2m+1)\frac{\pi}{2}")
        d.p("Grau médio de adensamento durante a rampa de carga (Tv ≤ Tc) e depois dela (Tv > Tc):")
        d.eq(r"U=\frac{T_v}{T_c}\left\{1-\frac{2}{T_v}\sum\frac{1}{M^4}\left[1-e^{-M^2T_v}\right]\right\}")
        d.eq(r"U=1-\frac{2}{T_c}\sum\frac{1}{M^4}\left[e^{M^2T_c}-1\right]e^{-M^2T_v}")
        d.eq(rf"c_v={pot(cv, 3, True)}" + rf"\ m^2/dia\qquad H={tx(H)}\ m\qquad H_d={tx(hd)}\ m")
        if w0["drenos"]:
            d.h(2, "Drenos verticais")
            d.p("Os drenos somam o adensamento radial Ur (HAN, 2015), com o tempo contado da entrada de cada carga ou da instalação do dreno, o que vier depois:")
            d.eq(r"U_r=1-e^{-8T_h/F(n)}\qquad T_h=\frac{c_h\,t}{d_e^2}\qquad F(n)=\frac{n^2}{n^2-1}\ln n-\frac{3n^2-1}{4n^2}\qquad n=\frac{d_e}{d_w}")
            d.eq(r"U_{v,r}=1-(1-U_v)(1-U_r)")
            for q in w0["drenos"]:
                g = q["dado"]
                d.p(f"{q['nome']}: malha {MALHAS[g['malha']]}, de = {'1,05' if g['malha'] == 'triangular' else '1,13'}·b = {br(q['de'], 3)} m; dw = {br(q['dw'], 4)} m"
                    + (", de 2(bp + tp)/π" if g["tipo"] != "areia" else "") + f"; n = {br(q['n'], 1)}; F(n) = {br(q['F'], 3)}; ch = {pot(w0['ch'])} m²/dia.")
                if q["lamb"] < 1:
                    d.p(f"Os drenos entram {br(q['L'])} m na camada de {br(w0['H'])} m, sem atravessá-la, e o grau é reduzido com λ = L/H = {br(q['lamb'], 3)}:")
                    d.eq(r"U=\lambda\,U_{v,r}+(1-\lambda)\,U_v")
            d.p("Não entram o amolgamento em volta do dreno (smear) nem a resistência do poço, como no GEO5.")
        lin, t = [], 0.0
        for q, w in zip(c["etapas"][1:], f["etapas"][1:]):
            t += q["duracao"]
            lin.append([str(q["n"]), q["nome"], "–" if q["final"] else br(t, 0), "–" if q["final"] else br(cv * t / hd ** 2, 3), br(w["U"] * 100, 1), br(w["s"] * 1000, 1)])
        d.tab(["Etapa", "Descrição", "Tempo (dias)", "Tv", "U (%)", "Recalque (mm)"], lin, "U é a média da camada, com cada carga contada a partir da etapa em que entrou.", "Adensamento no furo de maior recalque")
        d.img(figs["tempo"], "Recalque no tempo, furo de maior recalque")
    if c["secundario"] and c["metodo"] != "nen":
        q = c["secundario"]
        d.h(1, "Adensamento secundário")
        d.p(f"O GEO5 só calcula o recalque secundário no método NEN. Aqui ele é só deste cálculo e não entra na conferência com o GEO5. A partir de tp = {br(q['tp'], 0)} dias, até ts = {br(q['ts'], 0)} dias, cada camada que recebeu carga soma:")
        d.eq(r"s_{i,d}=C_\alpha\,h_i\,\log\frac{t}{t_p}")
        d.p(f"No furo de maior recalque ele vale **{br(e['s_sec2'] * 1000, 1)} mm** até ts, e o recalque sem ele é {br((e['s'] - e['s_sec2']) * 1000, 1)} mm.")
    # ------------------------------------------------------------ 6
    d.h(1, "Resultados ao longo do terreno")
    d.img(figs["bacia"], "Bacia de recalque por etapa")
    v = next(q for q in r["verificacoes"] if q["id"] == "dist")
    d.p(f"A maior distorção entre furos vizinhos é {valor_ver(v, v['valor'])}, entre x = {br(ult['dist'][1])} m e x = {br(ult['dist'][2])} m. É a distorção do terreno, sem a rigidez de uma estrutura apoiada nele.")
    d.img(figs.get("mapa_sz"), "Acréscimo de tensão vertical, última etapa")
    d.img(figs.get("mapa_s"), "Recalque dentro do solo, última etapa")
    if otim:
        from . import otimizador_memoria
        otimizador_memoria.capitulo(d, c, otim, pasta)
    # ------------------------------------------------------------ 7
    if geo:
        d.h(1, "Conferência no GEO5")
        d.p("O mesmo caso foi calculado no GEO5 2024, módulo Settlement. O programa leva os dados ao GEO5, roda a análise e lê o relatório.")
        for leg, arq in geo["fotos"]:
            d.img(arq, leg, "GEO5 2024, Fine")
        d.tab(["Grandeza", "Este cálculo", "GEO5", "Diferença"], [[x["nome"], br(x["app"], x["casas"]), br(x["geo5"], x["casas"]), x["txt"]] for x in comp["linhas"]], comp["nota"], "Este cálculo × GEO5")
        d.p("**Os dois cálculos conferem dentro da tolerância.**" if comp["confere"] else "**Há diferença acima da tolerância: " + "; ".join(comp["fora"]) + ".**")
    tal = dados_talude(c)
    if tal:
        d.h(1, "Verificação que falta: ruptura do aterro")
        d.p(f"Esta memória trata só do recalque. A ruptura global do aterro na condição não drenada, logo depois de lançado, tem de ser verificada à parte, por exemplo no app de estabilidade de taludes, com H = {br(tal['H'])} m, face 1V:{br(tal['n'])}H e, na argila mole, c' = Su e φ' = 0.")
    refs = REFS + ([REF_HAN] if any(q["drenos"] for q in c["etapas"]) else []) + ([REF_METODO[c["metodo"]]] if c["metodo"] in REF_METODO else [])
    d.referencias(sorted(refs))
    return d


def gerar(c, r, figs, pasta, geo=None, comp=None, formatos=("pdf", "docx"), log=print, otim=None):
    pasta = Path(pasta)
    d = documento(c, r, figs, geo, comp, otim, pasta)
    out = {"html": str(para_html(d, pasta / "memoria.html"))}
    if "pdf" in formatos:
        pdf, _ = para_pdf(para_latex(d, pasta / "latex", "memoria"), pasta / "memoria.html", log)
        if pdf:
            alvo = pasta / "memoria.pdf"
            alvo.write_bytes(Path(pdf).read_bytes())
            out["pdf"] = str(alvo)
    if "docx" in formatos:
        w = para_docx(d, pasta / "memoria.docx", log)
        if w:
            out["docx"] = str(w)
    return out
