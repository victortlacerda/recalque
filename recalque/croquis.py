"""Figuras da memória (PNG, coloridas): seção, vista 3D, tensões no furo crítico, bacia de recalque, mapas e curva no tempo."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .calculo import z_em  # noqa: E402

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 10})
SOLOS = ("#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0")
ATERRO, AGUA, CARGA, ROCHA = "#bfc3c9", "#1565c0", "#c62828", "#4e342e"
CORES = ("#155a8a", "#c62828", "#1b7a3d", "#8e44ad", "#d35400", "#00838f", "#5d4037")


def br(v, casas=2):
    t = f"{v:.{casas}f}"
    if t.startswith("-") and not t.strip("-0."):
        t = t[1:]
    return t.replace(".", ",").replace("-", "−")


def _salvar(fig, arq):
    fig.savefig(arq, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(arq)


def fundo(c, r=None):
    """Cota de baixo do desenho: a base incompressível ou um pouco além da zona de influência."""
    if c["incompressivel"]:
        return min(p[1] for p in c["incompressivel"]) - 0.6
    zb = min((p[1] for cm in c["camadas"][:-1] for p in cm["base"]), default=min(p[1] for p in c["terreno"]))
    zi = max((e["zona_max"] for e in r["etapas"]), default=0) if r else 0
    return min(zb, min(p[1] for p in c["terreno"]) - zi) - 0.1 * (c["x_max"] - c["x_min"])


def topo(c):
    return max([p[1] for p in c["terreno"]] + [p[1] for e in c["etapas"] for a in e["aterros"] for p in a["pontos"]])


def _solo(ax, c, zb, nomes=True):
    x0, x1 = c["x_min"], c["x_max"]
    alto = c["terreno"]
    for i, cm in enumerate(c["camadas"]):
        b = cm.get("base") or [[x0, zb], [x1, zb]]
        xs = sorted({p[0] for p in alto + b if x0 <= p[0] <= x1} | {x0, x1})
        t = [max(zb, z_em(alto, x)) for x in xs]
        q = [max(zb, z_em(b, x)) for x in xs]
        ax.fill_between(xs, q, t, color=SOLOS[i % len(SOLOS)], lw=0, zorder=1)
        ax.plot(xs, t, color="#8a6d3b", lw=1.1 if i == 0 else 0.7, zorder=2)
        if nomes and max(a - d for a, d in zip(t, q)) > 0:
            xm = x0 + 0.02 * (x1 - x0)
            ax.text(xm, (max(zb, z_em(alto, xm)) + max(zb, z_em(b, xm))) / 2, cm["nome"], fontsize=9, va="center", zorder=5)
        alto = b
    if c["na"]:
        xs = [p[0] for p in c["na"]]
        ax.plot(xs, [p[1] for p in c["na"]], color=AGUA, lw=1.1, ls=(0, (6, 3)), zorder=4)
        ax.text(x1, z_em(c["na"], x1), " NA", color=AGUA, fontsize=9, va="center")
    if c["incompressivel"]:
        ax.plot([p[0] for p in c["incompressivel"]], [p[1] for p in c["incompressivel"]], color=ROCHA, lw=2, zorder=4)
        ax.text(x1, z_em(c["incompressivel"], x1), " base incompressível", color=ROCHA, fontsize=8, va="center")


def _seta(c):
    H = topo(c) - min(p[1] for p in c["terreno"]) or 0.06 * (c["x_max"] - c["x_min"])
    return max(0.35 * H, 0.03 * (c["x_max"] - c["x_min"]))


def _cargas(ax, c, ate=None, textos=True):
    u = _seta(c)
    k = 0
    for e in c["etapas"][:ate]:
        for a in e["aterros"]:
            xs = sorted({p[0] for p in a["pontos"]} | {p[0] for p in a["sob"] if a["pontos"][0][0] <= p[0] <= a["pontos"][-1][0]})
            ax.fill_between(xs, [z_em(a["sob"], x) for x in xs], [z_em(a["pontos"], x) for x in xs], facecolor=ATERRO, edgecolor="#333", lw=1, zorder=3)
            if textos:
                xm = (a["pontos"][0][0] + a["pontos"][-1][0]) / 2
                ax.text(xm, 0.7 * z_em(a["sob"], xm) + 0.3 * z_em(a["pontos"], xm), f"{c['solos_aterro'][a['solo']]['nome']} (etapa {e['n']})", ha="center", va="center", fontsize=9, zorder=5)
        for q in e["drenos"]:
            for x in np.linspace(q["x"], q["x"] + q["l"], max(2, min(60, int(q["l"] / q["b"]) + 1))):
                z = z_em(e["superficie"], x) if q["z"] is None else q["z"]
                ax.plot([x, x], [z, z - q["lp"]], color="#00695c", lw=0.9, ls=(0, (4, 1.5)), zorder=5)
            if textos:
                xm = q["x"] + q["l"] / 2
                ax.text(xm, (z_em(e["superficie"], xm) if q["z"] is None else q["z"]) - q["lp"], f"{q['nome']}: b = {br(q['b'])} m", color="#00695c", ha="center", va="top", fontsize=8.5, zorder=6, bbox=dict(fc="white", ec="none", pad=0.5, alpha=0.8))
        for s in e["sobrecargas"]:
            xa, xb = s["x"], s["x"] + s.get("l", 0)
            z = s["z"] if s["z"] is not None else z_em(e.get("superficie") or c["terreno"], (xa + xb) / 2)
            k += 1
            un = {"concentrated": "kN", "line": "kN/m"}.get(s["tipo"], "kPa")
            for x in (np.linspace(xa, xb, 7) if xb > xa else [xa]):
                ax.annotate("", (x, z), (x, z + u), arrowprops=dict(arrowstyle="-|>", color=CARGA, lw=1), zorder=6)
            if xb > xa:
                ax.plot([xa, xb], [z + u] * 2, color=CARGA, lw=1, zorder=6)
            q = br(s["q"], 1) + (" a " + br(s["q2"], 1) if "q2" in s else "")
            if textos:
                ax.text((xa + xb) / 2, z + 1.1 * u, f"{s['nome']} = {q} {un}", color=CARGA, ha="center", va="bottom", fontsize=9, zorder=6)


def cota(ax, a, b, txt, vertical=False):
    ax.annotate("", b, a, arrowprops=dict(arrowstyle="<|-|>", color="#333", lw=0.8, shrinkA=0, shrinkB=0, mutation_scale=8))
    ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, txt, fontsize=8.5, ha="right" if vertical else "center", va="center" if vertical else "bottom",
            rotation=90 if vertical else 0, bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.8), zorder=7)


def _eixos(ax, c):
    ax.set_xlim(c["x_min"], c["x_max"])
    ax.set_xlabel("x (m)")
    ax.set_ylabel("z (m)")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def secao(c, r, arq):
    zb = fundo(c, r)
    L, Hh = c["x_max"] - c["x_min"], topo(c) - zb
    fig, ax = plt.subplots(figsize=(6.6, min(6.5, max(3.0, 6.6 * Hh / L + 1.2))))
    _solo(ax, c, zb)
    _cargas(ax, c)
    x = c["x_max"] - 0.06 * L
    carga = _seta(c) * 1.1 + 0.05 * L if any(e["sobrecargas"] for e in c["etapas"]) else 0.0       # setas e o texto delas
    alto = c["terreno"]
    for cm in c["camadas"][:-1]:
        a, b = z_em(alto, x), z_em(cm["base"], x)
        if a - b > 1e-9:
            cota(ax, (x, a), (x, b), br(a - b), True)
        alto = cm["base"]
    for e in c["etapas"]:
        for a in e["aterros"]:
            p = a["pontos"]
            z = max(q[1] for q in p) + 0.05 * Hh + carga
            for q, w in zip(p, p[1:]):
                cota(ax, (q[0], z), (w[0], z), br(w[0] - q[0]))
    _eixos(ax, c)
    ax.set_ylim(zb, topo(c) + 0.16 * Hh + carga)
    ax.set_aspect("equal", adjustable="box")
    return _salvar(fig, arq)


def vista3d(c, r, arq, giro=32, altura=24):
    """Corte extrudado, como a vista 3D do GEO5: solo em amarelo, aterro em cinza."""
    zb, a, e = fundo(c, r), math.radians(giro), math.radians(altura)
    x0, x1 = c["x_min"], c["x_max"]
    L = 0.6 * (x1 - x0)

    def P(x, z, y):
        return x * math.cos(a) - y * math.sin(a), z * math.cos(e) + (x * math.sin(a) + y * math.cos(a)) * math.sin(e)

    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    sup = c["terreno"]
    for et in c["etapas"]:
        for at in et["aterros"]:
            sup = [q for q in at["sob"] if q[0] < at["pontos"][0][0]] + at["pontos"] + [q for q in at["sob"] if q[0] > at["pontos"][-1][0]]
    sup = [q for q in sup if x0 <= q[0] <= x1]
    for p, q in sorted(zip(sup, sup[1:]), key=lambda t: -(t[0][0] + t[1][0])):
        xm = (p[0] + q[0]) / 2
        no_aterro = z_em(sup, xm) > z_em(c["terreno"], xm) + 0.02
        ax.fill(*zip(P(*p, 0), P(*q, 0), P(*q, L), P(*p, L)), facecolor="#d3d6da" if no_aterro else "#efe0a8", edgecolor="#555" if no_aterro else "#8a6d3b", lw=0.8)
    ax.fill(*zip(P(x0, zb, 0), P(x0, z_em(sup, x0), 0), P(x0, z_em(sup, x0), L), P(x0, zb, L)), facecolor="#d8c48c", edgecolor="#8a6d3b", lw=0.7)
    alto = c["terreno"]
    for i, cm in enumerate(c["camadas"]):
        b = cm.get("base") or [[x0, zb], [x1, zb]]
        t = [q for q in alto if x0 <= q[0] <= x1]
        f = [(x, max(zb, z)) for x, z in t] + [(x, max(zb, z)) for x, z in b[::-1] if x0 <= x <= x1]
        ax.fill(*zip(*(P(x, z, 0) for x, z in f)), facecolor=SOLOS[i % len(SOLOS)], edgecolor="#8a6d3b", lw=0.7)
        alto = b
    for et in c["etapas"]:
        for at in et["aterros"]:
            f = at["pontos"] + [q for q in at["sob"][::-1] if at["pontos"][0][0] < q[0] < at["pontos"][-1][0]]
            ax.fill(*zip(*(P(x, z, 0) for x, z in f)), facecolor=ATERRO, edgecolor="#333", lw=1.1)
        for s in et["sobrecargas"]:
            xa, xb = s["x"], s["x"] + s.get("l", 0)
            u = 0.07 * (x1 - x0)
            larg = 0 if s["tipo"] == "line" else min(L, s.get("b", L))
            for y in ([0.0] if not larg else np.linspace(0, larg, 4)):
                for x in np.linspace(xa, xb, 5 if xb > xa else 1):
                    z = s["z"] if s["z"] is not None else z_em(sup, x)
                    ax.annotate("", P(x, z, y), P(x, z + u, y), arrowprops=dict(arrowstyle="-|>", color=CARGA, lw=0.8))
    X, Y = P(x0, z_em(sup, x0), 0)
    for (dx, dz), n in (((0.12 * (x1 - x0), 0), "x"), ((0, 0.12 * (x1 - x0)), "z")):
        X2, Y2 = P(x0 + dx, z_em(sup, x0) + dz, 0)
        ax.annotate("", (X2, Y2), (X, Y), arrowprops=dict(arrowstyle="-|>", color="black", lw=1.1))
        ax.text(X2, Y2, " " + n, fontsize=9)
    ax.set_aspect("equal")
    ax.axis("off")
    return _salvar(fig, arq)


def tensoes(c, r, arq):
    """σor, σz e limite da zona de influência no furo do maior recalque, na última etapa."""
    et = r["etapas"][-1]
    f = r["furos"][et["k_max"]]
    e = f["etapas"][-1]
    zmax = min(f["d"][-1], max(1.35 * e["zona"], 0.5))
    ok = f["zt"] - f["zm"] <= zmax
    p = (f["zt"] - f["zm"])[ok]
    fig, ax = plt.subplots(figsize=(6.0, 4.6))
    ax.plot(f["so"][ok], p, color="#8a6d3b", lw=1.6, label=r"$\sigma_{or}$ geostática efetiva")
    ax.plot(e["sz"][ok], p, color=CARGA, lw=1.6, label=r"$\sigma_z$ da carga")
    leg = r"$m\cdot\sigma_{or}$" if c["zona"] == "estrutural" else f"{br(c['percentual'], 0)} % de " + r"$\sigma_{or}$"
    ax.plot(f["lim"][ok], p, color="#555", lw=1.2, ls="--", label=leg)
    base = f["lim"][ok] if c["zona"] == "estrutural" else np.zeros_like(p)
    ax.fill_betweenx(p, base, e["sz"][ok], where=e["dz"][ok] > 0, color=CARGA, alpha=0.18, lw=0, label="tensão que comprime o solo")
    if e["zona"] > 0:
        ax.axhline(e["zona"], color=AGUA, lw=1.2, ls="-.", label=f"fim da zona de influência, {br(e['zona'])} m")
    for q in c["camadas"][:-1]:
        d = f["zt"] - z_em(q["base"], f["x"])
        if 0 < d < zmax:
            ax.axhline(d, color="#8a6d3b", lw=0.6)
    ax.set_ylim(zmax, 0)
    ax.set_xlim(left=0)
    ax.set_xlabel("tensão vertical (kPa)")
    ax.set_ylabel("profundidade abaixo do terreno (m)")
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=9, frameon=False)
    ax.grid(alpha=0.3)
    return _salvar(fig, arq)


def bacia(c, r, arq):
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    for k, et in enumerate(r["etapas"][1:]):
        s = np.array(et["s"]) * 1000
        ax.plot(r["xs"], s, color=CORES[k % len(CORES)], lw=1.6, label=f"etapa {et['n']}: {et['nome']}, máx. {br(et['s_max'] * 1000, 1)} mm em x = {br(et['x_max'])} m")
        ax.plot(et["x_max"], et["s_max"] * 1000, "o", color=CORES[k % len(CORES)], ms=4)
    ax.invert_yaxis()
    ax.set_xlim(c["x_min"], c["x_max"])
    ax.set_xlabel("x (m)")
    ax.set_ylabel("recalque (mm)")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=9, frameon=False)
    return _salvar(fig, arq)


def campo(r, i, qual):
    """Malha (x, z, valor) dos furos: σz ou recalque do ponto (soma das fatias de baixo para cima)."""
    X, Z, V = [], [], []
    for f in r["furos"]:
        e = f["etapas"][i]
        if qual == "sz":
            z, v = f["zm"], e["sz"]
        else:
            u = np.concatenate([np.cumsum((e["eps"] + e["sec"])[::-1] * f["h"][::-1])[::-1], [0.0]]) * 1000
            z, v = f["zt"] - f["d"], u
        X += [f["x"]] * len(z)
        Z += list(z)
        V += list(v)
    return np.array(X), np.array(Z), np.array(V)


def mapa(c, r, qual, arq):
    zb = fundo(c, r)
    X, Z, V = campo(r, -1, qual)
    k = Z >= zb - 3
    if np.nanmax(V[k]) <= 0:
        return None
    zg = np.linspace(zb, max(p[1] for p in c["terreno"]), 90)
    grade = []
    xs = r["xs"]
    for x in xs:
        s = X == x
        o = np.argsort(Z[s])
        col = np.interp(zg, Z[s][o], V[s][o])
        col[zg > z_em(c["terreno"], x) + 1e-9] = np.nan
        grade.append(col)
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    cf = ax.contourf(xs, zg, np.array(grade).T, levels=12, cmap="turbo")
    fig.colorbar(cf, ax=ax, shrink=0.85, label="σz (kPa)" if qual == "sz" else "recalque do ponto (mm)")
    _cargas(ax, c, textos=False)
    for cm in c["camadas"][:-1]:
        ax.plot([p[0] for p in cm["base"]], [p[1] for p in cm["base"]], color="white", lw=0.8)
    zona = [f["zt"] - e for f, e in zip(r["furos"], r["etapas"][-1]["zona"])]
    ax.plot(xs, zona, color="black", lw=1.3, ls="--", label="fim da zona de influência")
    ax.set_ylim(zb, topo(c) + 0.12 * (topo(c) - zb))
    _eixos(ax, c)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.18), frameon=False, fontsize=9)
    return _salvar(fig, arq)


def tempo(c, r, arq):
    from .calculo import curva_tempo
    t, s, marcas = curva_tempo(c, r)
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.semilogx(t, s * 1000, color=CORES[0], lw=1.8)
    for (tm, sm, nome), cor in zip(marcas, CORES[1:]):
        ax.plot(tm, sm * 1000, "o", color=cor, ms=5, label=f"{nome}: {br(tm, 0)} dias, {br(sm * 1000, 1)} mm")
    ax.axhline(r["etapas"][-1]["s_max"] * 1000, color="#555", ls="--", lw=1, label=f"recalque total, {br(r['etapas'][-1]['s_max'] * 1000, 1)} mm")
    ax.invert_yaxis()
    ax.set_xlabel("tempo (dias, escala logarítmica)")
    ax.set_ylabel("recalque (mm)")
    ax.grid(alpha=0.3, which="both")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=9, frameon=False)
    return _salvar(fig, arq)


def tudo(c, r, pasta):
    pasta = Path(pasta)
    out = {"secao": secao(c, r, pasta / "fig_secao.png"), "3d": vista3d(c, r, pasta / "fig_3d.png"),
           "tensoes": tensoes(c, r, pasta / "fig_tensoes.png"), "bacia": bacia(c, r, pasta / "fig_bacia.png"),
           "mapa_sz": mapa(c, r, "sz", pasta / "fig_mapa_sz.png"), "mapa_s": mapa(c, r, "s", pasta / "fig_mapa_s.png")}
    if c["adensamento"]:
        out["tempo"] = tempo(c, r, pasta / "fig_tempo.png")
    return out
