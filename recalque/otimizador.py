"""Otimizador opcional: drenos verticais e sobrecarga temporária para cumprir um prazo com o recalque residual que o usuário aceita.

Módulo separado: só lê o caso e o cálculo manual, e nada no resto do app depende dele.

A sobrecarga temporária é um aterro a mais sobre a crista, com os mesmos taludes, posto junto com o último aterro e retirado no prazo.
Residual = recalque total da carga permanente menos o que já ocorreu no prazo, no furo onde sobra mais."""
from __future__ import annotations

import copy
import itertools
import math

from . import calculo as K
from .caso import ErroCaso, normalizar, num, opc

MAX_COMB = 3000
CAMPOS = {"b": "espaçamento b dos drenos", "lp": "comprimento lp dos drenos", "hs": "altura da sobrecarga temporária"}
NOMES = {"economica": "mais econômica", "menos_dreno": "menos dreno", "equilibrada": "equilibrada", "conservadora": "mais conservadora", "menor_sobrecarga": "menor sobrecarga"}


# ------------------------------------------------------------------ entradas
def faixa(o, k):
    """Valores da faixa; None se o usuário deixou os três campos vazios (a medida fica fixa)."""
    if all(o.get(f"{k}_{x}") in (None, "") for x in ("min", "max", "passo")):
        return None
    onde = f"otimizador, {CAMPOS[k]}"
    a, b = (num(o, f"{k}_{x}", onde, minimo=0.0, rotulo=r) for x, r in (("min", "o mínimo"), ("max", "o máximo")))
    if b < a:
        raise ErroCaso(f"{onde}: o mínimo é maior que o máximo")
    if b == a:
        return [round(a, 2)]
    p = num(o, f"{k}_passo", onde, positivo=True, rotulo="o passo")
    if (b - a) / p > MAX_COMB:
        raise ErroCaso(f"{onde}: o passo é pequeno demais para a faixa")
    v = [round(a + i * p, 2) for i in range(int((b - a) / p + 1e-6) + 1)]
    return sorted(set(v + [round(b, 2)]))                          # o máximo entra mesmo se o passo não chega nele


def crista(c):
    """Onde a sobrecarga se apoia: (etapa do último aterro, x0, x1, z, n esquerdo, n direito, solo)."""
    ets = [i for i, e in enumerate(c["etapas"]) if e["aterros"]]
    if not ets:
        raise ErroCaso("otimizador: a sobrecarga temporária precisa de um aterro no caso")
    i = ets[-1]
    sup = c["etapas"][i]["superficie"]
    z = max(p[1] for p in sup)
    ks = [k for k, p in enumerate(sup) if abs(p[1] - z) < 1e-6]
    a, b = ks[0], ks[-1]
    if b == a or a == 0 or b == len(sup) - 1 or b - a != len(ks) - 1:
        raise ErroCaso("otimizador: a sobrecarga temporária precisa de um aterro com uma crista horizontal")
    n = [abs(sup[k][0] - sup[v][0]) / (z - sup[v][1]) for k, v in ((a, a - 1), (b, b + 1))]
    return i, sup[a][0], sup[b][0], z, n[0], n[1], c["etapas"][i]["aterros"][-1]["solo"]


def com_sobrecarga(c, hs, topo=False):
    """Caso com a sobrecarga posta, e o volume dela (m³ por metro de aterro). topo=True leva a altura também à superfície (app de taludes)."""
    if hs <= 0:
        return c, 0.0
    i, x0, x1, z, n0, n1, solo = crista(c)
    if x1 - x0 - (n0 + n1) * hs < 0.01:
        return None, 0.0                                           # os taludes se encontram antes dessa altura
    p = [[x0, z], [x0 + n0 * hs, z + hs], [x1 - n1 * hs, z + hs], [x1, z]]
    d = copy.deepcopy(c)
    e = d["etapas"][i]
    dono = next((q for q in reversed(e["aterros"]) if all(abs(K.z_em(q["pontos"], x) - z) < 1e-6 for x in (x0, x1))), None)
    if dono:                                                       # mesmo aterro, mais alto: a carga toda parte da mesma base, como se o usuário o digitasse assim
        dono["pontos"] = [q for q in dono["pontos"] if q[0] < x0 - 1e-9] + p + [q for q in dono["pontos"] if q[0] > x1 + 1e-9]
    else:
        e["aterros"].append({"pontos": p, "solo": solo, "sob": c["etapas"][i]["superficie"]})
    if topo:
        for t in d["etapas"][i:]:
            t["superficie"] = [q for q in t["superficie"] if q[0] <= x0] + p[1:3] + [q for q in t["superficie"] if q[0] >= x1]
    return d, hs * (x1 - x0 - (n0 + n1) * hs / 2)


def com_drenos(c, b, lp):
    """Etapas com os drenos trocados; só os campos informados mudam. None se o espaçamento é pequeno demais para o dreno."""
    d = {**c, "etapas": [{**e, "drenos": [{**q, "b": q["b"] if b is None else b, "lp": q["lp"] if lp is None else lp} for q in e["drenos"]]} for e in c["etapas"]]}
    for e in d["etapas"]:
        for q in e["drenos"]:
            if q["b"] <= 0 or q["lp"] <= 0 or K.diametros(q)[2] <= 1.5:
                return None
    return d


def metros_de_dreno(c):
    """Metros de dreno por metro de aterro: cada dreno atende 0,866·b² na malha triangular e b² na quadrada."""
    return sum(q["l"] / ((math.sqrt(3) / 2 if q["malha"] == "triangular" else 1.0) * q["b"] ** 2) * q["lp"] for e in c["etapas"] for q in e["drenos"])


# ------------------------------------------------------------------ recalque no prazo
def _primario(c, fs):
    """Por furo, os acréscimos do primário de cada etapa: (início, rampa, na camada que adensa, nas outras)."""
    a, out = c["adensamento"], []
    for f in fs:
        dentro = (f["cam"] >= a["topo"]) & (f["cam"] < a["base"])
        inc, ant, t0 = [], (0.0, 0.0), 0.0
        for et, e in zip(c["etapas"][1:], f["etapas"][1:]):
            q = e["eps"] * f["h"]
            v = (float(q[dentro].sum()), float(q[~dentro].sum()))
            if v != ant:
                inc.append((t0, et["duracao"] if et["carga"] == "linear" else 0.0, v[0] - ant[0], v[1] - ant[1]))
            ant, t0 = v, t0 + et["duracao"]
        out.append((inc, ant))
    return out


class Estudo:
    """Guarda o que não muda entre as combinações: as tensões e deformações só dependem da altura da sobrecarga."""

    def __init__(self, c, desconta):
        self.c, self.desconta = c, desconta
        self.xs = K.furos(c)
        self.fs = [K.analisar_furo(c, x) for x in self.xs]
        self.perm = _primario(c, self.fs)
        u = [f["etapas"][-1] for f in self.fs]
        self.total = [e["s"] for e in u]
        self.vale = [i for i, s in enumerate(self.total) if s > 1e-6]
        self.carga = {0.0: (self.perm, 0.0)}

    def carregar(self, hs):
        if hs not in self.carga:
            d, vol = com_sobrecarga(self.c, hs)
            self.carga[hs] = None if d is None else (_primario(d, [K.analisar_furo(d, x) for x in self.xs]), vol)
        return self.carga[hs]

    def tempos(self, d):
        return {i: K.tempo_adensamento(d, self.xs[i]) for i in self.vale}

    def furo(self, i, ws, prim, t):
        """(residual, U da camada que adensa) do furo i com a retirada da sobrecarga no tempo t."""
        inc, (arg, _) = prim[i]
        s = [0.0, 0.0]
        for ini, tc, q, o in inc:
            if t > ini:
                s[0] += q * K.grau_total(ws[i], t, ini, tc)
                s[1] += o * (min(1.0, (t - ini) / tc) if tc else 1.0)
        final = self.perm[i][1]
        argila = s[0] if self.desconta else min(s[0], final[0])
        f, e = self.fs[i], self.fs[i]["etapas"][-1]
        sec = e["s_sec"] * K.parte_secundaria(self.c, t) + K.secundario_ate(self.c, f, e, t)
        return max(0.0, self.total[i] - argila - min(s[1], final[1]) - sec), s[0] / arg if arg > 0 else 1.0

    def residual(self, ws, prim, t):
        """(maior residual em m, índice do furo, U médio nesse furo)."""
        r = [(*self.furo(i, ws, prim, t), i) for i in self.vale]
        m = max(r, key=lambda q: q[0])
        return m[0], m[2], m[1]

    def prazo_minimo(self, ws, prim, limite, t0, t1):
        """Primeiro dia em que o residual cabe no limite; antes de t0 a carga ainda não está toda posta."""
        if self.residual(ws, prim, t0)[0] <= limite:
            return t0
        for _ in range(12):
            m = (t0 + t1) / 2
            t0, t1 = (m, t1) if self.residual(ws, prim, m)[0] > limite else (t0, m)
        return t1


# ------------------------------------------------------------------ escolha
def escolher(ap):
    """Mais econômica: menor custo. Mais conservadora: maior folga. Equilibrada: mais perto do ponto ideal (menor custo e maior folga do
    conjunto, cada eixo de 0 a 1), só entre as que nenhuma outra vence nos dois. Menor sobrecarga: menor altura que passa, a melhor para a ruptura. São sempre opções diferentes, como na
    cortina atirantada. Sem os preços não há custo: entram a de menos dreno, a conservadora e a de menor sobrecarga."""
    if not ap:
        return {}
    out, usados = {}, []
    def por(k, lista, chave):
        livres = [q for q in lista if not any(q is u for u in usados)]
        if livres:
            out[k] = min(livres, key=chave)
            usados.append(out[k])
    if ap[0]["custo"] is not None:
        por("economica", ap, lambda q: (q["custo"], -q["folga"]))
        por("conservadora", ap, lambda q: (-round(q["folga"], 6), q["custo"]))
        c0, c1, f0, f1 = (f(q[k] for q in ap) for k in ("custo", "folga") for f in (min, max))
        bons = [q for q in ap if not any(w["custo"] <= q["custo"] and w["folga"] > q["folga"] + 1e-6 or w["custo"] < q["custo"] and w["folga"] >= q["folga"] for w in ap)]
        por("equilibrada", bons, lambda q: math.hypot((q["custo"] - c0) / (c1 - c0) if c1 > c0 else 0.0, (f1 - q["folga"]) / (f1 - f0) if f1 > f0 else 0.0))
    else:
        por("menos_dreno", ap, lambda q: (q["dreno_m"], q["sobrecarga_m3"]))
        por("conservadora", ap, lambda q: (-round(q["folga"], 6), q["dreno_m"]))
    hs = min(q["hs"] for q in ap)
    if all(q["hs"] > hs + 1e-9 for q in usados):
        por("menor_sobrecarga", [q for q in ap if q["hs"] == hs], lambda q: (q["custo"] if q["custo"] is not None else q["dreno_m"], -q["folga"]))
    return {k: out[k] for k in NOMES if k in out}


def buscar(entrada, log=lambda *_: None):
    """entrada: o caso como o usuário escreveu, com o bloco "otimizador"."""
    o, c = entrada.get("otimizador") or {}, normalizar(entrada)
    if not c["adensamento"]:
        raise ErroCaso("otimizador: marque o cálculo do recalque no tempo (adensamento) na aba Configurações")
    prazo = num(o, "prazo", "otimizador", positivo=True, rotulo="o prazo (dias)")
    limite = num(o, "residual", "otimizador", positivo=True, rotulo="o recalque residual aceito (mm)") / 1000
    preco = {k: opc(o, k, "otimizador", minimo=0.0, rotulo=r) for k, r in (("preco_dreno", "o preço do dreno"), ("preco_sobrecarga", "o preço da sobrecarga"))}
    fx = {k: faixa(o, k) for k in CAMPOS}
    if not any(fx.values()):
        raise ErroCaso("otimizador: informe a faixa (mínimo, máximo e passo) de pelo menos uma medida")
    drenos = [q for e in c["etapas"] for q in e["drenos"]]
    if (fx["b"] or fx["lp"]) and not drenos:
        raise ErroCaso("otimizador: o caso não tem drenos; inclua os drenos na aba Etapas e cargas ou deixe vazias as faixas deles")
    n = math.prod(len(v) for v in fx.values() if v)
    if n > MAX_COMB:
        raise ErroCaso(f"otimizador: {n} combinações; aumente os passos (limite {MAX_COMB})")
    # a sobrecarga só sai depois de toda a carga posta
    t, pronto = 0.0, 0.0
    for e in c["etapas"][1:]:
        if e["aterros"] or e["sobrecargas"]:
            pronto = t + (e["duracao"] if e["carga"] == "linear" else 0.0)
        t += e["duracao"]
    if prazo <= pronto:
        raise ErroCaso(f"otimizador: o prazo tem de ser maior que {pronto:g} dias, quando a última carga do caso termina de entrar")
    est = Estudo(c, bool(o.get("desconta_secundario")))
    if not est.vale:
        raise ErroCaso("otimizador: a carga do caso não causa recalque")
    altura = None
    if any(e["aterros"] for e in c["etapas"]):
        i = [k for k, e in enumerate(c["etapas"]) if e["aterros"]][-1]
        altura = max(p[1] - K.z_em(c["terreno"], p[0]) for p in c["etapas"][i]["superficie"])
    log(f"Otimizador: {n} combinações")
    linhas, invalidas, tempos = [], 0, {}
    for hs, b, lp in itertools.product(fx["hs"] or [0.0], fx["b"] or [None], fx["lp"] or [None]):
        carga = est.carregar(hs)
        if (b, lp) not in tempos:
            d = com_drenos(c, b, lp)
            tempos[b, lp] = d and (d, est.tempos(d))
        if carga is None or tempos[b, lp] is None:
            invalidas += 1
            continue
        d, ws = tempos[b, lp]
        r, k, U = est.residual(ws, carga[0], prazo)
        q = {"hs": hs, "b": drenos[0]["b"] if b is None and drenos else b, "lp": drenos[0]["lp"] if lp is None and drenos else lp, "residual": r * 1000, "x": est.xs[k], "U": U,
             "s_prazo": (est.total[k] - r) * 1000, "dreno_m": metros_de_dreno(d), "sobrecarga_m3": carga[1], "altura": None if altura is None else altura + hs, "passa": r <= limite + 1e-9, "_": (b, lp)}
        q["folga_residual"] = 1 - r / limite
        linhas.append(q)
    if not linhas:
        raise ErroCaso("otimizador: nenhuma combinação cabe na geometria; diminua a sobrecarga ou aumente o espaçamento dos drenos")
    ap = [q for q in linhas if q["passa"]]
    varia = [k for k, v in (("preco_dreno", "dreno_m"), ("preco_sobrecarga", "sobrecarga_m3")) if len({round(q[v], 6) for q in linhas}) > 1]
    com_custo = all(preco[k] is not None for k in varia)
    for q in ap:
        tm = est.prazo_minimo(tempos[q["_"]][1], est.carga[q["hs"]][0], limite, max(pronto, 1e-6), prazo)
        q["dias"], q["folga_prazo"] = tm, 1 - tm / prazo
        q["folga"] = min(q["folga_residual"], q["folga_prazo"])
    for q in linhas:
        q["custo"] = q["dreno_m"] * (preco["preco_dreno"] or 0) + q["sobrecarga_m3"] * (preco["preco_sobrecarga"] or 0) if com_custo and any(v is not None for v in preco.values()) else None
    esc = escolher(ap)
    curvas = {}
    for k, q in esc.items():
        ws, prim = tempos[q["_"]][1], est.carga[q["hs"]][0]
        ts = [pronto + (1.25 * prazo - pronto) * i / 40 for i in range(41)]
        curvas[k] = {"t": ts, "r": [est.residual(ws, prim, t)[0] * 1000 for t in ts]}
    ap.sort(key=lambda q: (q["custo"] if q["custo"] is not None else q["dreno_m"], q["sobrecarga_m3"]))
    perto = min(linhas, key=lambda q: q["residual"])
    for q in linhas:
        q.pop("_")
    log(f"Otimizador: {len(ap)} de {n} passam")
    return {"prazo": prazo, "limite": limite * 1000, "combinacoes": n, "invalidas": invalidas, "passam": len(ap), "faixas": {k: v for k, v in fx.items() if v}, "precos": preco,
            "faltam_precos": [] if com_custo else [k for k in varia if preco[k] is None], "escolhas": esc, "curvas": curvas, "aprovadas": ap[:40], "mais_perto": None if ap else perto,
            "desconta": est.desconta, "drenos": bool(drenos), "altura": altura, "secundario": max(e["s_sec"] + e["s_sec2"] for e in (f["etapas"][-1] for f in est.fs)) * 1000}
