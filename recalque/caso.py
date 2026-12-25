"""Caso de recalque: leitura e conferência dos valores. Valor que falta vira erro, nunca um número adotado em silêncio.

Eixos do GEO5 Settlement: x para a direita, z para cima (m). O GEO5 guarda coordenadas com duas casas; o caso é
arredondado do mesmo jeito para os dois cálculos usarem os mesmos números."""
from __future__ import annotations

import json
import math
from pathlib import Path

from .calculo import GAMA_W, z_em

METODOS = {"eoed": "Módulo oedométrico (Analysis using oedometric modulus)",
           "C": "Constante de compressão (Analysis using compression constant)",
           "Cc": "Índice de compressão (Analysis using compression index)",
           "nen": "NEN, Buismann e Ladd (primário e secundário)",
           "soft": "Solo mole, λ (Soft soil model)",
           "janbu": "Teoria de Janbu (Janbu's theory)",
           "dmt": "Módulo confinado do dilatômetro (DMT, constrained modulus)"}
ZONAS = {"percentual": "percentual da tensão geostática (by percentage of Sigma,Or)", "estrutural": "resistência estrutural (based on structural strength)"}
JANBU = {"cohesionless": "solo não coesivo (expoente j)", "coarse": "solo grosso (j = 1)", "sand": "areia e silte (j = 0,5)",
         "oc_sand": "areia e silte sobreadensados", "cohesive": "solo coesivo (j = 0)", "oc_cohesive": "solo coesivo sobreadensado"}
SOBRECARGAS = {"strip": "faixa (strip)", "trapezoidal": "trapezoidal (trapezoid)", "concentrated": "força numa área l × b (concentrated)", "line": "em linha (line)"}
MALHAS = {"triangular": "triangular", "quadrada": "quadrada (square)"}
DRENOS = {"geodreno": "geodreno, fita plástica (Plastic drains)", "areia": "dreno de areia (Sand drains)"}
DRENAGEM = {"ambos": "para cima e para baixo", "cima": "só para cima", "baixo": "só para baixo"}


class ErroCaso(ValueError):
    pass


def num(d, k, onde, padrao=None, minimo=None, positivo=False, rotulo=None):
    v, r = d.get(k), rotulo or k
    if v in (None, ""):
        if padrao is None:
            raise ErroCaso(f"{onde}: falta {r}")
        v = padrao
    try:
        v = float(str(v).replace(",", "."))
    except ValueError:
        raise ErroCaso(f"{onde}: {r} não é um número ({v!r})") from None
    if not math.isfinite(v):
        raise ErroCaso(f"{onde}: {r} não é um número finito")
    if positivo and v <= 0:
        raise ErroCaso(f"{onde}: {r} tem de ser maior que zero")
    if minimo is not None and v < minimo:
        raise ErroCaso(f"{onde}: {r} tem de ser pelo menos {minimo:g}")
    return v


def opc(d, k, onde, **kw):
    return None if d.get(k) in (None, "") else num(d, k, onde, **kw)


def pontos(p, onde, minimo=2):
    if isinstance(p, str):
        p = [q.replace(",", ".").split() for q in p.replace("\n", ";").split(";") if q.strip()]
    try:
        p = [[round(float(str(v).replace(",", ".")), 2) for v in q] for q in p or []]
    except (TypeError, ValueError):
        raise ErroCaso(f"{onde}: escreva os pontos como x z; x z; x z") from None
    if len(p) < minimo or any(len(q) != 2 or not all(math.isfinite(v) for v in q) for q in p):
        raise ErroCaso(f"{onde}: são precisos pelo menos {minimo} pontos, cada um com x e z")
    if any(b[0] < a[0] for a, b in zip(p, p[1:])):
        raise ErroCaso(f"{onde}: os pontos têm de seguir da esquerda para a direita")
    if any(b[0] == a[0] for a, b in zip(p, p[1:])):
        raise ErroCaso(f"{onde}: dois pontos com o mesmo x (trecho vertical) não são aceitos no recalque")
    return p


def linha(v, onde, x0, x1):
    """Linha de lado a lado do modelo: um número (cota horizontal) ou pontos."""
    if isinstance(v, (int, float)) or (isinstance(v, str) and len(v.replace(";", " ").split()) == 1):
        z = round(num({"z": v}, "z", onde), 2)
        return [[x0, z], [x1, z]]
    p = pontos(v, onde)
    if p[0][0] > x0 or p[-1][0] < x1:
        raise ErroCaso(f"{onde}: a linha tem de ir de x = {x0:g} até x = {x1:g} m")
    return p


def solo(s, onde, c, aterro=False):
    d = {"nome": str(s.get("nome") or onde).strip(), "gamma": num(s, "gamma", onde, positivo=True, rotulo="γ")}
    if aterro:
        d["gamma_sat"] = num(s, "gamma_sat", onde, padrao=d["gamma"], positivo=True, rotulo="γsat")
        return d
    d["gamma_sat"] = num(s, "gamma_sat", onde, positivo=True, rotulo="γsat")
    if d["gamma_sat"] <= GAMA_W:
        raise ErroCaso(f"{onde}: γsat tem de ser maior que γw = {GAMA_W:g} kN/m³")
    m = c["metodo"]
    if c["zona"] == "estrutural":
        d["m"] = num(s, "m", onde, minimo=0.0, rotulo="o coeficiente de resistência estrutural m")
    p = lambda k, r: num(s, k, onde, positivo=True, rotulo=r)                 # noqa: E731
    if m == "eoed":
        modo = d["eoed_modo"] = s.get("eoed_modo") or "Eoed"
        if modo == "Eoed":
            d["Eoed"] = p("Eoed", "o módulo oedométrico Eoed (MPa)") * 1000
        elif modo == "Edef":
            d["Edef"], d["nu"] = p("Edef", "o módulo de deformação Edef (MPa)") * 1000, num(s, "nu", onde, minimo=0.0, rotulo="ν")
            if d["nu"] >= 0.5:
                raise ErroCaso(f"{onde}: ν tem de ser menor que 0,5")
            d["Eoed"] = d["Edef"] / (1 - 2 * d["nu"] ** 2 / (1 - d["nu"]))
        elif modo == "curva":
            q = s.get("curva")
            if isinstance(q, str):
                q = [t.replace(",", ".").split() for t in q.replace("\n", ";").split(";") if t.strip()]
            try:
                q = [[float(a), float(b)] for a, b in q or []]
            except (TypeError, ValueError):
                raise ErroCaso(f"{onde}: escreva a curva oedométrica como σef ε; σef ε (kPa e adimensional)") from None
            if len(q) < 2 or any(b[0] <= a[0] or b[1] <= a[1] for a, b in zip(q, q[1:])):
                raise ErroCaso(f"{onde}: a curva oedométrica precisa de pelo menos 2 pontos com σef e ε crescentes")
            d["curva"] = q
        else:
            raise ErroCaso(f"{onde}: forma do módulo desconhecida")
    elif m == "C":
        d["C"] = p("C10", "C10") * math.log(10) if s.get("c_modo") == "C10" else p("C", "a constante de compressão C")
    elif m in ("Cc", "nen"):
        d["Cc"], d["e0"] = p("Cc", "o índice de compressão Cc"), p("e0", "o índice de vazios inicial e0")
        if m == "nen":
            _pre(s, d, onde)
            d["Cr"] = p("Cr", "o índice de recompressão Cr") if d.get("OCR", 2) > 1 else opc(s, "Cr", onde) or d["Cc"]
            for k, r in (("Ca", "Cα"), ("Car", "Cαr")):
                d[k] = num(s, k, onde, minimo=0.0, rotulo=r) if c["secundario"] else 0.0
            if c["secundario"]:
                d["tp"], d["ts"] = c["secundario"]["tp"], c["secundario"]["ts"]
    elif m == "soft":
        d["lam"] = p("lam", "λ") if (s.get("lam_modo") or "lam") == "lam" else p("Cc", "Cc") / (math.log(10) * (1 + p("e0", "e")))
    elif m == "dmt":
        d["M"] = p("M", "o módulo confinado MDMT (MPa)") * 1000 if (s.get("m_modo") or "M") == "M" else 1000 / p("mv", "mv (1/MPa)")
    elif m == "janbu":
        t = d["janbu"] = s.get("janbu") or ""
        if t not in JANBU:
            raise ErroCaso(f"{onde}: escolha o tipo de solo da teoria de Janbu")
        d["m_j"] = p("m_j", "o módulo de Janbu m")
        if t == "cohesionless":
            d["j"] = p("j", "o expoente de tensão j")
        if t.startswith("oc_"):
            d["mr"] = p("mr", "o módulo de recompressão mr")
            _pre(s, d, onde)
    if c["adensar"]:
        if (s.get("cv_modo") or "k") == "cv":
            d["cv"] = p("cv", "o coeficiente de adensamento cv (m²/dia)")
        else:
            d["k"] = p("k", "a permeabilidade k (m/dia)")
            E = d.get("Eoed") or (num(s, "Eoed", onde, positivo=True, rotulo="Eoed (MPa), usado em cv = k·Eoed/γw") * 1000)
            d["cv"] = E * d["k"] / GAMA_W
        d["ch"] = opc(s, "ch", onde, positivo=True, rotulo="ch (m²/dia)") or d["cv"]      # vazio: igual ao cv
    if c["secundario"] and m != "nen":
        d["Ca"] = num(s, "Ca", onde, minimo=0.0, rotulo="Cα (0 se a camada não tem recalque secundário)")
    return d


def _pre(s, d, onde):
    if s.get("pre_modo") == "sigma_p":
        d["sigma_p"] = num(s, "sigma_p", onde, positivo=True, rotulo="a tensão de pré-adensamento σp (kPa)")
    else:
        d["OCR"] = num(s, "OCR", onde, minimo=1.0, rotulo="a razão de pré-adensamento OCR")


def normalizar(e):
    c = {"nome": str(e.get("nome") or "Recalque"), "obra": str(e.get("obra") or ""), "autor": str(e.get("autor") or "")}
    c["metodo"], c["zona"] = e.get("metodo"), e.get("zona")
    if c["metodo"] not in METODOS:
        raise ErroCaso("configurações: escolha o método de cálculo do recalque")
    if c["zona"] not in ZONAS:
        raise ErroCaso("configurações: escolha o critério da zona de influência")
    c["percentual"] = num(e, "percentual", "zona de influência", positivo=True, rotulo="o percentual de σor") if c["zona"] == "percentual" else 0.0
    c["zona_continua"] = False
    ad = e.get("adensamento") or {}
    c["adensar"] = bool(ad.get("ativo"))
    sc = e.get("secundario") or {}
    c["secundario"] = None
    if sc.get("ativo"):
        c["secundario"] = {k: num(sc, k, "recalque secundário", positivo=True, rotulo=r) for k, r in (("tp", "o tempo tp do fim do primário"), ("ts", "o tempo ts"))}
        if c["secundario"]["ts"] <= c["secundario"]["tp"]:
            raise ErroCaso("recalque secundário: ts tem de ser maior que tp")
    c["x_min"], c["x_max"] = (round(num(e, k, "modelo", rotulo=r), 2) for k, r in (("x_min", "o x mínimo"), ("x_max", "o x máximo")))
    if c["x_max"] <= c["x_min"]:
        raise ErroCaso("modelo: o x máximo tem de ser maior que o x mínimo")
    x0, x1 = c["x_min"], c["x_max"]
    c["terreno"] = linha(e.get("terreno") if e.get("terreno") not in (None, "", []) else 0.0, "terreno", x0, x1)
    if not e.get("camadas"):
        raise ErroCaso("o caso não tem camadas de solo")
    cams, ant, n = [], c["terreno"], len(e["camadas"])
    for i, s in enumerate(e["camadas"]):
        d = solo(s, f"camada {i + 1}", c)
        if i < n - 1:
            if s.get("base") not in (None, "", []):
                d["base"] = linha(s["base"], f"base da camada {i + 1}", x0, x1)
            else:
                h = round(num(s, "espessura", f"camada {i + 1}", positivo=True, rotulo="a espessura"), 2)
                d["base"] = [[x, round(z - h, 2)] for x, z in ant]
            xs = sorted({p[0] for p in ant + d["base"]})
            if any(z_em(d["base"], x) > z_em(ant, x) + 1e-9 for x in xs):
                raise ErroCaso(f"camada {i + 1}: a base sobe acima do topo da camada")
            ant = d["base"]
        cams.append(d)
    if len({d["nome"] for d in cams}) != n:
        raise ErroCaso("duas camadas têm o mesmo nome; use nomes diferentes")
    c["camadas"] = cams
    inc = e.get("incompressivel")
    c["incompressivel"] = linha(inc, "base incompressível", x0, x1) if inc not in (None, "", []) else None
    if c["incompressivel"] and any(z_em(c["incompressivel"], x) >= z_em(c["terreno"], x) for x in {p[0] for p in c["terreno"] + c["incompressivel"]}):
        raise ErroCaso("base incompressível: tem de ficar abaixo do terreno")
    c["na"] = linha(e["na"], "nível d'água", x0, x1) if e.get("na") not in (None, "", []) else None
    f = dict(e.get("furos") or {})
    if isinstance(f.get("refino"), str):
        f["refino"] = pontos(f["refino"], "furos: espessura das fatias", 1) if f["refino"].strip() else None
    c["furos"] = {"padrao": f.get("padrao") or "exact", "n": int(num(f, "n", "furos", padrao=20, minimo=1)),
                  "refino": [[float(a), float(b)] for a, b in f.get("refino") or [[0, .1], [2, .3], [5, .5], [10, 2], [30, 10]]]}
    r = c["furos"]["refino"]
    if c["furos"]["padrao"] not in ("exact", "minimal") or r[0][0] != 0 or any(b[0] <= a[0] for a, b in zip(r, r[1:])) or any(q[1] <= 0 for q in r):
        raise ErroCaso("furos: o refinamento começa na profundidade 0, com profundidades crescentes e espessuras positivas")
    c["solos_aterro"] = [solo(s, f"solo de aterro {i + 1}", c, True) for i, s in enumerate(e.get("solos_aterro") or [])]
    if {s["nome"] for s in c["solos_aterro"]} & {d["nome"] for d in cams}:
        raise ErroCaso("um solo de aterro tem o mesmo nome de uma camada; use nomes diferentes")
    c["etapas"] = [{"n": 1, "nome": "Tensões iniciais", "aterros": [], "sobrecargas": [], "drenos": [], "superficie": c["terreno"], "na": c["na"], "duracao": 0.0, "carga": "inicio", "final": False}]
    sup, na = c["terreno"], c["na"]
    ets = e.get("etapas") or []
    if not ets:
        raise ErroCaso("inclua pelo menos uma etapa com aterro ou sobrecarga")
    for i, q in enumerate(ets, 2):
        on = f"etapa {i}"
        et = {"n": i, "nome": str(q.get("nome") or f"Etapa {i}"), "aterros": [], "sobrecargas": []}
        for at in [q["aterro"]] if q.get("aterro") else []:
            p = forma_aterro(at, sup, f"{on}, aterro", x0, x1)
            p = _apoiar(p, sup, on)
            if p[0][0] < x0 or p[-1][0] > x1:
                raise ErroCaso(f"{on}: o aterro passa dos limites do modelo")
            nomes = [s["nome"] for s in c["solos_aterro"]]
            if at.get("solo") not in nomes:
                raise ErroCaso(f"{on}: escolha o solo do aterro")
            et["aterros"].append({"pontos": p, "solo": nomes.index(at["solo"]), "sob": sup})
            sup = _por_cima(sup, p)
        et["superficie"] = sup                      # sobrecarga sem cota (on terrain) fica na superfície desta etapa
        for j, s in enumerate(q.get("sobrecargas") or [], 1):
            os_ = f"{on}, sobrecarga {j}"
            t = s.get("tipo")
            if t not in SOBRECARGAS:
                raise ErroCaso(f"{os_}: escolha o tipo")
            d = {"tipo": t, "nome": str(s.get("nome") or f"q{i}.{j}"), "x": round(num(s, "x", os_), 2), "q": num(s, "q", os_, rotulo="a intensidade"),
                 "z": None if s.get("z") in (None, "") else round(num(s, "z", os_), 2)}
            if t != "line":
                d["l"] = round(num(s, "l", os_, positivo=True, rotulo="o comprimento l"), 2)
            if t == "trapezoidal":
                d["q2"] = num(s, "q2", os_, rotulo="q2")
            if t == "concentrated":
                d["y"] = round(num(s, "y", os_, padrao=0.0), 2)
                d["b"] = round(num(s, "b", os_, positivo=True, rotulo="a largura b"), 2)
            if d["x"] < x0 or d["x"] + d.get("l", 0) > x1:
                raise ErroCaso(f"{os_}: passa dos limites do modelo")
            et["sobrecargas"].append(d)
        et["drenos"] = [dreno(v, f"{on}, drenos {j}", f"Drenos {i}.{j}", x0, x1) for j, v in enumerate(q.get("drenos") or [], 1)] if c["adensar"] else []
        if q.get("na") not in (None, "", []):
            na = linha(q["na"], f"{on}, nível d'água", x0, x1)
        et["na"] = na
        et["final"] = bool(q.get("final")) and c["adensar"]
        et["carga"] = q.get("carga") or "inicio"
        if et["carga"] not in ("inicio", "linear"):
            raise ErroCaso(f"{on}: forma de aplicação da carga desconhecida")
        et["duracao"] = num(q, "duracao", on, positivo=True, rotulo="a duração (dias)") if c["adensar"] and not et["final"] else 0.0
        c["etapas"].append(et)
    faixas = sorted((v["x"], v["x"] + v["l"]) for t in c["etapas"] for v in t["drenos"])
    if any(b[0] < a[1] - 1e-9 for a, b in zip(faixas, faixas[1:])):
        raise ErroCaso("drenos verticais: duas áreas de drenos se sobrepõem em x")
    c["adensamento"] = None
    if c["adensar"]:
        a = {"topo": int(num(ad, "topo", "adensamento", padrao=1, minimo=1)) - 1, "base": int(num(ad, "base", "adensamento", padrao=1, minimo=1)),
             "drenagem": ad.get("drenagem") or ""}
        if a["drenagem"] not in DRENAGEM:
            raise ErroCaso("adensamento: escolha a direção da saída da água")
        if not a["topo"] < a["base"] <= n:
            raise ErroCaso("adensamento: a primeira e a última camada que adensam estão trocadas")
        if a["base"] == n:
            raise ErroCaso("adensamento: a última camada não tem base; o GEO5 pede a interface de baixo da camada que adensa. Crie uma camada abaixo dela, mesmo com o mesmo solo")
        if not c["etapas"][-1]["final"]:
            raise ErroCaso("adensamento: marque o recalque total (Overall settlement) na última etapa")
        if any(t["final"] for t in c["etapas"][:-1]):
            raise ErroCaso("adensamento: só a última etapa pode ser a do recalque total")
        c["adensamento"] = a
    c["s_adm"] = opc(e, "s_adm", "critérios", positivo=True, rotulo="o recalque admissível")
    c["dist_adm"] = opc(e, "dist_adm", "critérios", positivo=True, rotulo="a distorção admissível 1/β")
    c["s_pos"] = opc(e, "s_pos", "critérios", positivo=True, rotulo="o recalque admissível depois da obra")
    c["s_pos_etapa"] = int(num(e, "s_pos_etapa", "critérios", padrao=2, minimo=1)) if c["s_pos"] is not None else None
    if c["s_pos_etapa"] and c["s_pos_etapa"] >= len(c["etapas"]):
        raise ErroCaso("critérios: a etapa de referência do recalque depois da obra tem de vir antes da última")
    return c


def dreno(q, onde, nome, x0, x1):
    d = {"nome": str(q.get("nome") or nome), "malha": q.get("malha") or "", "tipo": q.get("tipo") or "", "z": None if q.get("z") in (None, "") else round(num(q, "z", onde), 2),
         "x": round(num(q, "x", onde, rotulo="o x de início da área"), 2)}
    if d["malha"] not in MALHAS:
        raise ErroCaso(f"{onde}: escolha a malha dos drenos")
    if d["tipo"] not in DRENOS:
        raise ErroCaso(f"{onde}: escolha o tipo de dreno")
    for k, r in (("l", "o comprimento da área"), ("lp", "o comprimento vertical lp"), ("b", "o espaçamento b")):
        d[k] = round(num(q, k, onde, positivo=True, rotulo=r), 2)
    if d["tipo"] == "areia":
        d["d"] = num(q, "d", onde, positivo=True, rotulo="o diâmetro d (m)")
    else:
        d["bp"], d["tp"] = num(q, "bp", onde, positivo=True, rotulo="a largura da fita bp (m)"), num(q, "tp", onde, positivo=True, rotulo="a espessura da fita tp (mm)") / 1000
    if d["x"] < x0 or d["x"] + d["l"] > x1:
        raise ErroCaso(f"{onde}: a área passa dos limites do modelo")
    dw = d["d"] if d["tipo"] == "areia" else 2 * (d["bp"] + d["tp"]) / math.pi
    if (1.05 if d["malha"] == "triangular" else 1.13) * d["b"] <= 1.5 * dw:
        raise ErroCaso(f"{onde}: o espaçamento b é pequeno demais para o tamanho do dreno")
    return d


def forma_aterro(at, sup, onde, x0, x1):
    """Pontos do aterro. Trapézio e trapézio com bermas saem das medidas; os pés vão até a superfície existente."""
    f = at.get("forma") or "pontos"
    if f == "pontos":
        return pontos(at.get("pontos"), onde, 3)
    if f not in ("trapezio", "bermas"):
        raise ErroCaso(f"{onde}: forma desconhecida")
    v = {k: num(at, k, onde, rotulo=r, **kw) for k, r, kw in (("xc", "o x do eixo", {}), ("crista", "a largura da crista", {"positivo": True}),
         ("cota", "a cota da crista", {}), ("ne", "o talude esquerdo 1:n", {"positivo": True}), ("nd", "o talude direito 1:n", {"positivo": True}))}
    if f == "bermas":
        v.update({k: num(at, k, onde, rotulo=r, positivo=k == "lb") for k, r in (("zb", "a cota da berma"), ("lb", "a largura da berma"))})
        if v["zb"] >= v["cota"]:
            raise ErroCaso(f"{onde}: a berma tem de ficar abaixo da crista")
    def lado(s, n):
        x, z = v["xc"] + s * v["crista"] / 2, v["cota"]
        q = [(x, z)]
        if z <= z_em(sup, x):
            raise ErroCaso(f"{onde}: a crista está abaixo da superfície")
        if f == "bermas":
            xb = x + s * n * (z - v["zb"])
            if v["zb"] <= z_em(sup, xb) or v["zb"] <= z_em(sup, xb + s * v["lb"]):
                raise ErroCaso(f"{onde}: a berma está abaixo da superfície")
            q += [(xb, v["zb"]), (xb + s * v["lb"], v["zb"])]
            x, z = q[-1]
        a, b = 0.0, max(abs(x - x0), abs(x - x1)) + 1.0
        if z - b / n > z_em(sup, x + s * b):
            raise ErroCaso(f"{onde}: o talude sai do modelo antes de tocar a superfície; aumente os limites em x")
        for _ in range(60):
            m = (a + b) / 2
            a, b = (m, b) if z - m / n > z_em(sup, x + s * m) else (a, m)
        return q + [(x + s * b, z_em(sup, x + s * b))]
    p = [[round(x, 2), round(z, 2)] for x, z in lado(-1, v["ne"])[::-1] + lado(1, v["nd"])]
    if p[0][0] < x0 or p[-1][0] > x1:
        raise ErroCaso(f"{onde}: o aterro passa dos limites do modelo; aumente os limites em x")
    return pontos(p, onde, 3)


def _apoiar(p, sup, onde):
    """As pontas do aterro ficam em cima do terreno; o meio não pode ficar abaixo dele."""
    p = [list(q) for q in p]
    for k in (0, -1):
        z = z_em(sup, p[k][0])
        if abs(p[k][1] - z) > 0.02:
            raise ErroCaso(f"{onde}: a ponta do aterro em x = {p[k][0]:g} m tem de tocar a superfície (z = {z:.2f} m)")
        p[k][1] = round(z, 2)
    xs = {q[0] for q in p} | {q[0] for q in sup if p[0][0] < q[0] < p[-1][0]}
    if any(z_em(p, x) < z_em(sup, x) - 0.02 for x in xs):
        raise ErroCaso(f"{onde}: o aterro passa por baixo da superfície")
    return p


def _por_cima(sup, p):
    return [q for q in sup if q[0] < p[0][0]] + p + [q for q in sup if q[0] > p[-1][0]]


def ler(caminho):
    return normalizar(json.loads(Path(caminho).read_text(encoding="utf-8")))
