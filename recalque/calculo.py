"""Cálculo manual do recalque, com as mesmas hipóteses do GEO5 Settlement.

Coordenadas: x para a direita, z para cima (m), como no GEO5. Tensões em kPa, recalques em metros por dentro.

1. Furos de cálculo (holes) ao longo de x; cada furo é dividido em fatias (refinement) até a base incompressível.
2. Tensão geostática efetiva σor no meio da fatia, com o terreno e a água da 1ª etapa.
3. Acréscimo σz de Boussinesq: o aterro e as sobrecargas viram faixas; carga concentrada e retangular são tridimensionais.
4. Zona de influência: a fatia deforma enquanto σz > m·σor (resistência estrutural) ou σz > x%·σor.
5. Recalque da fatia pelo método escolhido; a soma das fatias é o recalque do furo.
6. Adensamento: o recalque da camada que adensa é multiplicado pelo grau U de cada carregamento."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

GAMA_W = 10.0            # valor fixo do GEO5 (ajuda: "Unit weight of water is assumed in the program equal to 10 kN/m3")
N_SEGMENTOS = 10         # ajuda: carga trapezoidal "automatically subdivided in the program into ten segments"
PROF_MAX = 250.0         # ajuda, Stage settings: "The layers are introduced up to depth of 250 m"


# ------------------------------------------------------------------ geometria
def z_em(pts, x):
    """Cota de uma linha em x; fora dos pontos ela continua horizontal."""
    return float(np.interp(x, [p[0] for p in pts], [p[1] for p in pts]))


def colunas(c, x):
    """Limites (z de cima, z de baixo, índice da camada) das camadas em x. A última continua para baixo."""
    lim = [z_em(c["terreno"], x)]
    for cm in c["camadas"][:-1]:
        lim.append(min(lim[-1], z_em(cm["base"], x)))
    lim.append(-math.inf)
    return [(lim[i], lim[i + 1], i) for i in range(len(c["camadas"]))]


def altura_aterro(ap, terreno, x):
    if x <= ap[0][0] or x >= ap[-1][0]:
        return 0.0
    return max(0.0, z_em(ap, x) - z_em(terreno, x))


# ------------------------------------------------------------------ tensões
def faixa(x, z, a, b, q):
    """Faixa infinita uniforme q entre a e b; z é a profundidade abaixo da carga (vetor)."""
    z = np.asarray(z, float)
    zz = np.maximum(z, 1e-9)
    t2, t1 = np.arctan2(x - a, zz), np.arctan2(x - b, zz)
    s = q / math.pi * ((t2 - t1) + 0.5 * (np.sin(2 * t2) - np.sin(2 * t1)))
    return np.where(z > 0, s, 0.0)


def linear(x, d, xf, f):
    """Carga em linha infinita f (kN/m) perpendicular à seção, solução de Boussinesq integrada (Flamant)."""
    d = np.asarray(d, float)
    R2 = (x - xf) ** 2 + d ** 2
    with np.errstate(divide="ignore", invalid="ignore"):
        s = 2 * f * d ** 3 / (math.pi * R2 ** 2)
    return np.where((d > 1e-9) & (R2 > 1e-12), s, 0.0)


def _canto(a, b, z):
    """Fator de influência do canto de um retângulo a × b (Newmark)."""
    if a == 0 or b == 0:
        return np.zeros_like(z)
    s = np.sign(a) * np.sign(b)
    a, b = abs(a), abs(b)
    R = np.sqrt(a * a + b * b + z * z)
    return s / (2 * math.pi) * (np.arctan2(a * b, z * R) + a * b * z / R * (1 / (a * a + z * z) + 1 / (b * b + z * z)))


def retangular(x, z, a, b, y1, y2, q):
    z = np.asarray(z, float)
    zz = np.maximum(z, 1e-9)
    s = q * (_canto(b - x, y2, zz) - _canto(a - x, y2, zz) - _canto(b - x, y1, zz) + _canto(a - x, y1, zz))
    return np.where(z > 0, s, 0.0)


def parcelas(c, et):
    """Faixas do aterro e das sobrecargas de uma etapa: lista de dicionários prontos para o cálculo de σz."""
    out = []
    for at in et.get("aterros", []):
        g = c["solos_aterro"][at["solo"]]["gamma"]
        xs = sorted({p[0] for p in at["pontos"]} | {p[0] for p in at["sob"] if at["pontos"][0][0] < p[0] < at["pontos"][-1][0]})
        for a, b in zip(xs, xs[1:]):
            if b - a < 1e-9:
                continue
            h = [max(0.0, z_em(at["pontos"], t) - z_em(at["sob"], t)) for t in (a, b)]
            n = 1 if abs(h[0] - h[1]) < 1e-9 and abs(z_em(at["sob"], a) - z_em(at["sob"], b)) < 1e-9 else N_SEGMENTOS
            d = (b - a) / n
            for i in range(n):
                xm = a + (i + 0.5) * d
                out.append({"tipo": "faixa", "a": a + i * d, "b": a + (i + 1) * d, "z0": z_em(at["sob"], xm),
                            "q": g * (h[0] + (h[1] - h[0]) * (i + 0.5) / n)})
    for s in et.get("sobrecargas", []):
        x0, L = s["x"], s.get("l", 0.0)
        z0 = s["z"] if s.get("z") is not None else None
        nivel = lambda x: z0 if z0 is not None else z_em(et.get("superficie") or c["terreno"], x)            # noqa: E731
        if s["tipo"] == "strip":
            out.append({"tipo": "faixa", "a": x0, "b": x0 + L, "z0": nivel(x0 + L / 2), "q": s["q"]})
        elif s["tipo"] == "trapezoidal":
            d = L / N_SEGMENTOS
            for i in range(N_SEGMENTOS):
                out.append({"tipo": "faixa", "a": x0 + i * d, "b": x0 + (i + 1) * d, "z0": nivel(x0 + (i + 0.5) * d),
                            "q": s["q"] + (s["q2"] - s["q"]) * (i + 0.5) / N_SEGMENTOS})
        elif s["tipo"] == "concentrated":                  # como no GEO5: a força F se espalha na área l × b, com o centro a y do plano da seção
            out.append({"tipo": "ret", "a": x0, "b": x0 + L, "y1": s["y"] - s["b"] / 2, "y2": s["y"] + s["b"] / 2, "z0": nivel(x0 + L / 2), "q": s["q"] / (L * s["b"])})
        elif s["tipo"] == "line":
            out.append({"tipo": "linha", "a": x0, "z0": nivel(x0), "q": s["q"]})
    return out


def sigma_z(ps, x, z):
    """Acréscimo de tensão vertical das parcelas ps no furo x, nas cotas z (vetor)."""
    t = np.zeros_like(z, float)
    for p in ps:
        d = p["z0"] - z
        if p["tipo"] == "faixa":
            t += faixa(x, d, p["a"], p["b"], p["q"])
        elif p["tipo"] == "ret":
            t += retangular(x, d, p["a"], p["b"], p["y1"], p["y2"], p["q"])
        else:
            t += linear(x, d, p["a"], p["q"])
    return t


def geostatica(c, x, zs, na):
    """σor efetiva nas cotas zs do furo x: γ acima do nível d'água e γsat − γw abaixo dele."""
    zw = z_em(na, x) if na else -math.inf
    out = []
    for z in zs:
        s = 0.0
        for zt, zb, k in colunas(c, x):
            a, b = zt, max(zb, z)
            if b >= a:
                if zt <= z:
                    break
                continue
            sm = c["camadas"][k]
            seco = max(0.0, a - max(b, zw))
            s += sm["gamma"] * seco + (sm["gamma_sat"] - GAMA_W) * ((a - b) - seco)
        out.append(s)
    return np.array(out)


# ------------------------------------------------------------------ furos e fatias
def furos(c):
    f = c["furos"]
    x0, x1 = c["x_min"], c["x_max"]
    xs = {round(x0 + (x1 - x0) * i / f["n"], 6) for i in range(f["n"] + 1)}
    xs |= {round(p[0], 6) for p in c["terreno"]}
    if f["padrao"] == "exact":
        for cm in c["camadas"][:-1]:
            xs |= {round(p[0], 6) for p in cm["base"]}
    for et in c["etapas"]:
        for at in et["aterros"]:
            xs |= {round(p[0], 6) for p in at["pontos"]}
        for s in et["sobrecargas"]:
            xs.add(round(s["x"], 6))
            xs.add(round(s["x"] + s.get("l", 0.0), 6))
    return sorted(x for x in xs if x0 - 1e-9 <= x <= x1 + 1e-9)


def fatias(c, x):
    """Cotas das fatias do furo: refinamento por profundidade, interfaces, nível d'água e base incompressível."""
    zt = z_em(c["terreno"], x)
    fundo = PROF_MAX
    if c["incompressivel"]:
        fundo = min(fundo, max(0.0, zt - z_em(c["incompressivel"], x)))
    marcas = {fundo}
    for _, zb, _k in colunas(c, x):
        if zb > -math.inf:
            marcas.add(zt - zb)
    if c["na"]:
        marcas.add(zt - z_em(c["na"], x))
    ref = c["furos"]["refino"]
    marcas = sorted(m for m in {round(m, 6) for m in marcas | {r[0] for r in ref}} if 1e-6 < m <= fundo + 1e-9)
    d = [0.0]
    while d[-1] < fundo - 1e-6:
        h = [r[1] for r in ref if d[-1] >= r[0] - 1e-6][-1]
        prox = next(m for m in marcas if m > d[-1] + 1e-6)
        d.append(min(d[-1] + h, prox))
    return zt, np.array(d)


# ------------------------------------------------------------------ métodos de recalque
def eoed_da_curva(curva, s1, s2):
    """Módulo secante da curva oedométrica (pontos σef em kPa e ε) entre s1 e s2."""
    x = [0.0] + [p[0] for p in curva] if curva[0][0] > 0 else [p[0] for p in curva]
    y = [0.0] + [p[1] for p in curva] if curva[0][0] > 0 else [p[1] for p in curva]
    def e(s):
        if s <= x[-1]:
            return float(np.interp(s, x, y))
        return y[-1] + (s - x[-1]) * (y[-1] - y[-2]) / (x[-1] - x[-2])
    de = e(s2) - e(s1)
    return (s2 - s1) / de if de > 0 else math.inf


def deformacao(metodo, s, so, dz, literal=False):
    """Deformação vertical primária da fatia. so: σor efetiva; dz: acréscimo que comprime o solo.
    Com σp menor que σor o solo é tratado como normalmente adensado. O GEO5 aplica a fórmula de dois trechos mesmo assim e soma
    recalque; literal=True repete essa conta, só para a comparação (conferido em 25/12/2026)."""
    if dz <= 0:
        return 0.0
    r = (so + dz) / so if so > 0 else math.inf
    if metodo == "eoed":
        E = eoed_da_curva(s["curva"], so, so + dz) if s.get("curva") else s["Eoed"]
        return dz / E
    if metodo == "C":
        return math.log(r) / s["C"]
    if metodo == "Cc":
        return s["Cc"] / (1 + s["e0"]) * math.log10(r)
    if metodo == "nen":
        sp = pre_adensamento(s, so)
        k = 1 / (1 + s["e0"])
        if sp <= so and not (literal and s.get("sigma_p") is not None):
            return s["Cc"] * k * math.log10(r)
        if so + dz <= sp:
            return s["Cr"] * k * math.log10(r)
        return s["Cr"] * k * math.log10(sp / so) + s["Cc"] * k * math.log10((so + dz) / sp)
    if metodo == "soft":
        return s["lam"] * math.log(r)
    if metodo == "dmt":
        return dz / s["M"]
    if metodo == "janbu":
        t, m = s["janbu"], s["m_j"]
        if t == "cohesionless":
            j = s["j"]
            return (((so + dz) / 100) ** j - (so / 100) ** j) / (m * j)
        if t == "coarse":
            return dz / (100 * m)
        if t == "sand":
            return (math.sqrt(so + dz) - math.sqrt(so)) / (5 * m)
        if t == "cohesive":
            return math.log(r) / m
        sp, mr = pre_adensamento(s, so), s["mr"]
        f = (lambda a, b, mm: (math.sqrt(b) - math.sqrt(a)) / (5 * mm)) if t == "oc_sand" else (lambda a, b, mm: math.log(b / a) / mm)
        if sp <= so and not (literal and s.get("sigma_p") is not None):
            return f(so, so + dz, m)
        if so + dz <= sp:
            return f(so, so + dz, mr)
        return f(so, sp, mr) + f(sp, so + dz, m)
    raise ValueError(metodo)


def pre_adensamento(s, so):
    if s.get("sigma_p") is not None:
        return s["sigma_p"]
    return (s.get("OCR") or 1.0) * so


def secundario(s, so, dz):
    """NEN: compressão secundária da fatia, Cα·log(ts/tp); abaixo do pré-adensamento usa Cαr."""
    if dz <= 0 or not s.get("ts") or not s.get("tp") or s["ts"] <= s["tp"]:
        return 0.0
    ca = s["Car"] if so + dz <= pre_adensamento(s, so) else s["Ca"]
    return ca * math.log10(s["ts"] / s["tp"])


# ------------------------------------------------------------------ adensamento
_M400 = (2 * np.arange(400) + 1) * math.pi / 2
TERMOS_GEO5 = 6         # o GEO5 soma 6 termos da série (conferido na tabela de adensamento dele); muda só tempos muito curtos


@lru_cache(maxsize=65536)
def grau(Tv, Tc, termos=400):
    """Grau médio de adensamento vertical U com carga aplicada em rampa de fator de tempo Tc (Tc = 0: instantânea)."""
    _M = _M400[:termos]
    if Tv <= 0:
        return 0.0
    if Tc <= 0:
        return float(1 - np.sum(2 / _M ** 2 * np.exp(-_M ** 2 * Tv)))
    if Tv <= Tc:
        return float(Tv / Tc * (1 - 2 / Tv * np.sum((1 - np.exp(-_M ** 2 * Tv)) / _M ** 4)))
    return float(1 - 2 / Tc * np.sum((np.exp(-_M ** 2 * (Tv - Tc)) - np.exp(-_M ** 2 * Tv)) / _M ** 4))


def cv_medio(c, x):
    """cv da camada que adensa em x (m²/dia), média ponderada pelas espessuras, e a espessura dela."""
    a = c["adensamento"]
    H = soma = 0.0
    for zt, zb, k in colunas(c, x):
        if a["topo"] <= k < a["base"]:
            h = zt - max(zb, zt - PROF_MAX)
            H += h
            soma += h * c["camadas"][k]["cv"]
    return (soma / H if H > 0 else 0.0), H


def diametros(q):
    """Dreno: diâmetro equivalente dw, zona de influência de, n = de/dw e F(n) (malha triangular 1,05·b; quadrada 1,13·b)."""
    dw = q["d"] if q["tipo"] == "areia" else 2 * (q["bp"] + q["tp"]) / math.pi
    de = (1.05 if q["malha"] == "triangular" else 1.13) * q["b"]
    n = de / dw
    return dw, de, n, n * n / (n * n - 1) * math.log(n) - (3 * n * n - 1) / (4 * n * n)


def tempo_adensamento(c, x):
    """O que o adensamento usa no furo x: cv, ch, espessura H, percurso Hd e os drenos que passam ali."""
    a = c["adensamento"]
    cv, H = cv_medio(c, x)
    partes = [(zt, max(zb, zt - PROF_MAX), k) for zt, zb, k in colunas(c, x) if a["topo"] <= k < a["base"]]
    ch = sum((t - b) * c["camadas"][k]["ch"] for t, b, k in partes) / H if H > 0 else 0.0
    drenos, t = [], 0.0
    for et in c["etapas"]:
        for q in et["drenos"]:
            if q["x"] - 1e-9 <= x <= q["x"] + q["l"] + 1e-9 and H > 0:
                z = z_em(et["superficie"], x) if q["z"] is None else q["z"]
                L = sum(max(0.0, min(z, a_) - max(z - q["lp"], b_)) for a_, b_, _ in partes)
                dw, de, n, F = diametros(q)
                drenos.append({"inicio": t, "lamb": min(1.0, L / H), "L": L, "dw": dw, "de": de, "n": n, "F": F, "nome": q["nome"], "dado": q})
        t += et["duracao"]
    return {"cv": cv, "ch": ch, "H": H, "hd": H / 2 if a["drenagem"] == "ambos" else H, "drenos": drenos}


def grau_dreno(w, q, t):
    """Grau radial Ur de um dreno depois de t dias."""
    return 1 - math.exp(-8 * w["ch"] * t / q["de"] ** 2 / q["F"]) if t > 0 else 0.0


def grau_total(w, t, t0, tc, termos=400):
    """U no tempo t da carga que entrou em t0 com rampa tc: vertical, somado ao radial dos drenos e reduzido se eles não atravessam a camada."""
    if w["hd"] <= 0 or t <= t0:
        return 1.0 if w["hd"] <= 0 else 0.0
    u = grau(w["cv"] * (t - t0) / w["hd"] ** 2, w["cv"] * tc / w["hd"] ** 2, termos)
    for q in w["drenos"]:
        ur = grau_dreno(w, q, t - max(t0, q["inicio"]))
        u = q["lamb"] * (1 - (1 - u) * (1 - ur)) + (1 - q["lamb"]) * u
    return u


def secundario_ate(c, f, e, t):
    """Recalque secundário do cálculo manual (métodos em que o GEO5 não o calcula) até o tempo t, em m: Cα·h·log(t/tp)."""
    q = c["secundario"]
    if not q or c["metodo"] == "nen" or t <= q["tp"]:
        return 0.0
    ca = np.array([c["camadas"][k]["Ca"] for k in f["cam"]])
    return float(np.sum(np.where(e["dz"] > 0, ca * f["h"], 0.0))) * math.log10(min(t, q["ts"]) / q["tp"])


# ------------------------------------------------------------------ análise
def fundo_zona(c, x, zt):
    return min(PROF_MAX, zt - z_em(c["incompressivel"], x)) if c["incompressivel"] else PROF_MAX


def analisar_furo(c, x):
    """Todas as etapas de um furo. Devolve as fatias e, por etapa, σz, zona de influência, deformação e recalque."""
    zt, d = fatias(c, x)
    h = np.diff(d)
    zm = zt - (d[:-1] + d[1:]) / 2
    cols = colunas(c, x)
    cam = np.array([next(k for a, b, k in cols if b < z <= a) if len(cols) > 1 else 0 for z in zm])
    so = geostatica(c, x, zm, c["na"])
    if c["zona"] == "estrutural":
        lim = np.array([c["camadas"][k]["m"] for k in cam]) * so
    else:
        lim = c["percentual"] / 100 * so
    etapas, ps = [], []
    for et in c["etapas"]:
        ps = ps + parcelas(c, et) if et["n"] > 1 else []
        agua = geostatica(c, x, zm, et["na"]) - so if et["na"] is not None and et["na"] != c["na"] else 0.0       # rebaixamento: acréscimo de tensão efetiva
        e = {"n": et["n"]}
        # "": este cálculo, σz no meio da fatia; "_g": como o GEO5, σz no topo da fatia (conferido em 25/12/2026), só para a comparação
        for suf, z in (("", zm), ("_g", zt - np.maximum(d[:-1], 1e-6))):
            sz = sigma_z(ps, x, z) + agua
            ativo = np.cumsum(sz <= lim + 1e-9) == 0 if c["zona_continua"] else sz > lim
            dz = np.where(ativo, sz - lim if c["zona"] == "estrutural" else sz, 0.0)
            eps = np.array([deformacao(c["metodo"], c["camadas"][k], a, b, bool(suf)) for k, a, b in zip(cam, so, dz)])
            sec = np.zeros_like(eps)
            if c["metodo"] == "nen":
                sec = np.array([secundario(c["camadas"][k], a, b) for k, a, b in zip(cam, so, dz)])
            zona = float(np.max(np.where(ativo, d[1:], 0.0))) if ativo.any() else 0.0
            if suf and ativo.any():                     # o GEO5 interpola a zona entre os meios das fatias
                u = int(np.nonzero(ativo)[0][-1])
                if u + 1 < len(h) and lim[u + 1] > sz[u + 1]:
                    a, b = float(sz[u] - lim[u]), float(lim[u + 1] - sz[u + 1])
                    zona = min(float(zt - zm[u] + (zm[u] - zm[u + 1]) * a / (a + b)), fundo_zona(c, x, zt))
            e.update({"sz" + suf: sz, "dz" + suf: dz, "eps" + suf: eps, "sec" + suf: sec, "zona" + suf: zona,
                      "s_final" + suf: float(np.sum((eps + sec) * h)), "s_sec" + suf: float(np.sum(sec * h))})
        e["s_prim"] = float(np.sum(e["eps"] * h))
        etapas.append(e)
    f = {"x": x, "zt": zt, "d": d, "zm": zm, "h": h, "cam": cam, "so": so, "lim": lim, "etapas": etapas}
    t = 0.0
    for et, e in zip(c["etapas"], etapas):
        t += et["duracao"]
        e["U"], e["s"], e["s_geo5"] = None, e["s_final"], e["s_final_g"]
        e["s_sec2"] = secundario_ate(c, f, e, t if c["adensamento"] and not et["final"] else math.inf)
    if c["adensamento"]:
        _adensar(c, f)
    for e in etapas:                                       # s é o total; s_geo5 é só o que o GEO5 também calcula
        e["s"] += e["s_sec2"]
    return f


def _adensar(c, f):
    a, etapas, h, cam = c["adensamento"], f["etapas"], f["h"], f["cam"]
    w = f["tempo"] = tempo_adensamento(c, f["x"])
    dentro = (cam >= a["topo"]) & (cam < a["base"])
    inic, t = {}, 0.0
    for et in c["etapas"][1:]:
        inic[et["n"]] = t
        t += et["duracao"] or 0.0
    # o adensamento retarda o primário da camada que adensa; o secundário (NEN) entra à parte, de tp a ts
    for et, e in zip(c["etapas"][1:], etapas[1:]):
        e["incr"] = [float(np.sum(e[k][dentro] * h[dentro])) for k in ("eps", "eps_g")]
    for et, e in zip(c["etapas"][1:], etapas[1:]):
        if et["final"]:
            e["U"] = 1.0
            continue
        fim, saida = inic[et["n"]] + et["duracao"], []
        for k, (campo, termos) in enumerate((("eps", 400), ("eps_g", TERMOS_GEO5))):
            s, ant = 0.0, 0.0
            for et2, e2 in zip(c["etapas"][1:et["n"]], etapas[1:]):
                s += (e2["incr"][k] - ant) * grau_total(w, fim, inic[et2["n"]], et2["duracao"] if et2["carga"] == "linear" else 0.0, termos)
                ant = e2["incr"][k]
            if k == 0:
                e["U"] = s / ant if ant else 0.0
            saida.append(s + float(np.sum(e[campo][~dentro] * h[~dentro])))
        e["s"] = saida[0] + e["s_sec"] * parte_secundaria(c, fim)
        e["s_geo5"] = saida[1] + e["s_sec_g"] * parte_secundaria(c, fim, linear=True)


def parte_secundaria(c, t, linear=False):
    """Fração do secundário do método NEN no tempo t. Segue log t; a tabela do GEO5 cresce em linha reta de tp a ts."""
    q = c["secundario"]
    if not q or t <= q["tp"]:
        return 0.0
    if t >= q["ts"]:
        return 1.0
    return (t - q["tp"]) / (q["ts"] - q["tp"]) if linear else math.log(t / q["tp"]) / math.log(q["ts"] / q["tp"])


def calcular(c):
    fs = [analisar_furo(c, x) for x in furos(c)]
    etapas = []
    for i, et in enumerate(c["etapas"]):
        ss = [f["etapas"][i]["s"] for f in fs]
        k = int(np.argmax(ss))
        dist = [(abs(ss[j + 1] - ss[j]) / (fs[j + 1]["x"] - fs[j]["x"]), fs[j]["x"], fs[j + 1]["x"]) for j in range(len(fs) - 1)]
        etapas.append({"n": et["n"], "nome": et["nome"], "s_geo5": max(f["etapas"][i]["s_geo5"] for f in fs), "s_sec2": fs[k]["etapas"][i]["s_sec2"],
                       "s": ss, "s_max": ss[k], "x_max": fs[k]["x"], "k_max": k,
                       "zona_max": max(f["etapas"][i]["zona"] for f in fs), "zona_geo5": max(f["etapas"][i]["zona_g"] for f in fs), "zona": [f["etapas"][i]["zona"] for f in fs],
                       "dist": max(dist) if dist else (0.0, 0.0, 0.0), "U": fs[k]["etapas"][i]["U"]})
    ult = etapas[-1]
    ver = [{"id": "s", "nome": "Recalque máximo", "valor": ult["s_max"] * 1000, "limite": c["s_adm"], "un": "mm",
            "ok": None if c["s_adm"] is None else ult["s_max"] * 1000 <= c["s_adm"] + 1e-9}]
    ver.append({"id": "dist", "nome": "Distorção máxima do terreno (Δs/Δx)", "valor": ult["dist"][0], "limite": c["dist_adm"] and 1 / c["dist_adm"],
                "un": "", "ok": None if not c["dist_adm"] else ult["dist"][0] <= 1 / c["dist_adm"] + 1e-12})
    if c["s_pos"] is not None:
        ref = etapas[c["s_pos_etapa"] - 1]["s"]
        v = max(a - b for a, b in zip(ult["s"], ref)) * 1000
        ver.append({"id": "pos", "nome": f"Recalque depois da etapa {c['s_pos_etapa']}", "valor": v, "limite": c["s_pos"], "un": "mm", "ok": v <= c["s_pos"] + 1e-9})
    return {"furos": fs, "xs": [f["x"] for f in fs], "etapas": etapas, "verificacoes": ver, "ok": all(v["ok"] is not False for v in ver)}


def curva_tempo(c, r, n=70):
    """Recalque × tempo no furo de maior recalque: (t em dias, s em m, [(t, s, etapa)])."""
    f = r["furos"][r["etapas"][-1]["k_max"]]
    a = c["adensamento"]
    w = f["tempo"]
    cv, hd = w["cv"], w["hd"]
    dentro = (f["cam"] >= a["topo"]) & (f["cam"] < a["base"])
    inc, t0, ant = [], 0.0, (0.0, 0.0)
    for et, e in zip(c["etapas"][1:], f["etapas"][1:]):
        q = e["eps"] * f["h"]                       # o secundário do NEN entra depois, por parte_secundaria
        v = (float(q[dentro].sum()), float(q[~dentro].sum()))
        inc.append((t0, et["duracao"] if et["carga"] == "linear" else 0.0, v[0] - ant[0], v[1] - ant[1]))
        ant, t0 = v, t0 + et["duracao"]
    fim = max(t0, 1.0)
    if hd > 0 and cv > 0:
        fim = max(fim, min(2.0 * hd ** 2 / cv, 1e6))    # Tv = 2: U acima de 99 %
    if c["secundario"]:
        fim = max(fim, c["secundario"]["ts"])
    t = np.geomspace(1.0, fim, n)
    s = np.zeros_like(t)
    for i, ti in enumerate(t):
        for ini, tc, dentro_, fora in inc:
            if ti > ini:
                s[i] += dentro_ * grau_total(w, ti, ini, tc) + fora * (min(1.0, (ti - ini) / tc) if tc else 1.0)
        s[i] += secundario_ate(c, f, f["etapas"][-1], ti) + f["etapas"][-1]["s_sec"] * parte_secundaria(c, ti)
    marcas, tt = [], 0.0
    for et, e in zip(c["etapas"][1:], f["etapas"][1:]):
        if not et["final"]:
            tt += et["duracao"]
            marcas.append((tt, e["s"], et["nome"]))
    return t, s, marcas


def tempo_para(c, r, alvo=0.95):
    """Dias para a camada que adensa chegar ao grau alvo no furo de maior recalque, com toda a carga desde o início (referência para tp)."""
    w = r["furos"][r["etapas"][-1]["k_max"]]["tempo"]
    a, b = 1e-3, 1e8
    if w["hd"] <= 0 or grau_total(w, b, 0.0, 0.0) < alvo:
        return None
    for _ in range(80):
        m = math.sqrt(a * b)
        a, b = (m, b) if grau_total(w, m, 0.0, 0.0) < alvo else (a, m)
    return b


def camadas_sob_pre(c, r):
    """Camadas com σp informado menor que σor em alguma fatia que recalca: [(nome, σp, maior σor)]."""
    f, out = r["furos"][r["etapas"][-1]["k_max"]], []
    ativo = f["etapas"][-1]["dz"] > 0
    for k, s in enumerate(c["camadas"]):
        so = f["so"][ativo & (f["cam"] == k)]
        if s.get("sigma_p") is not None and len(so) and so.max() > s["sigma_p"] + 1e-9:
            out.append((s["nome"], s["sigma_p"], float(so.max())))
    return out


def dados_talude(c):
    """Altura, inclinação e camadas do aterro para a verificação de ruptura não drenada no app de taludes (None sem aterro)."""
    at = [a for e in c["etapas"] for a in e["aterros"]]
    if not at:
        return None
    sup = c["etapas"][-1]["superficie"]
    zc = max(p[1] for p in sup)
    crista = [p[0] for p in sup if abs(p[1] - zc) < 1e-6]
    faces = []
    for xp, topo in ((min(a["pontos"][0][0] for a in at), min(crista)), (max(a["pontos"][-1][0] for a in at), max(crista))):       # pés de fora: vale também para aterro sobre aterro
        z0 = z_em(c["terreno"], xp)
        if zc - z0 > 1e-6 and abs(topo - xp) > 1e-6:
            livre = abs((c["x_min"] if xp < topo else c["x_max"]) - xp)
            faces.append((zc - z0, abs(topo - xp) / (zc - z0), livre, xp))
    if not faces:
        return None
    H, n = max(q[0] for q in faces), min(q[1] for q in faces)
    x = (min(crista) + max(crista)) / 2
    a = c["adensamento"]
    cams = [{"nome": c["solos_aterro"][at[0]["solo"]]["nome"], "h": H, "gamma": c["solos_aterro"][at[0]["solo"]]["gamma"],
             "gamma_sat": c["solos_aterro"][at[0]["solo"]]["gamma_sat"], "mole": False}]
    fundo = 0.0
    cols = colunas(c, x)
    for i, (zt, zb, k) in enumerate(cols):
        h = zt - zb if zt - zb < PROF_MAX else None                  # None: a camada segue até o fundo
        mole = bool(a) and a["topo"] <= k < a["base"]
        cams.append({"nome": c["camadas"][k]["nome"], "h": h, "gamma": c["camadas"][k]["gamma"], "gamma_sat": c["camadas"][k]["gamma_sat"], "mole": mole})
        if mole or (h is not None and not a):
            fundo = cols[0][0] - zb
    et = [e for e in c["etapas"] if e["aterros"]][-1]                 # a água é a da etapa em que o último aterro entra
    xp = min(faces, key=lambda q: (q[1], -q[0]))[3]
    return {"H": H, "n": n, "camadas": cams, "k_fundo": max(1.0, math.ceil(10 * fundo / H + 1) / 10),
            "k_frente": max(q[2] for q in faces) / H, "k_tras": (max(crista) - min(crista)) / H,
            "na_pe": None if et["na"] is None else z_em(c["terreno"], xp) - z_em(et["na"], xp), "sobrecarga": any(e["sobrecargas"] for e in c["etapas"])}
