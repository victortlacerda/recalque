"""Confere o cálculo manual com soluções fechadas e integração numérica independente.  python testes/test_calculo.py"""
import copy
import json
import math
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from recalque import calculo as K, caso as C      # noqa: E402

BASE = {"nome": "t", "metodo": "eoed", "zona": "percentual", "percentual": 10, "x_min": -40, "x_max": 40, "terreno": 0, "na": -2, "incompressivel": -8,
        "camadas": [{"nome": "A", "gamma": 18, "gamma_sat": 20, "Eoed": 5, "m": 0.2}], "solos_aterro": [{"nome": "At", "gamma": 20}],
        "etapas": [{"sobrecargas": [{"tipo": "strip", "x": -30, "l": 60, "q": 100}]}]}


def caso(solo=None, **kw):
    c = copy.deepcopy(BASE)
    c.update(copy.deepcopy(kw))
    c["camadas"][0].update(solo or {})
    return K.calcular(C.normalizar(c))


def centro(r):
    return min(r["furos"], key=lambda f: abs(f["x"]))


def perto(a, b, tol, nome):
    assert abs(a - b) <= tol * max(abs(b), 1e-12), f"{nome}: {a} e {b}"


def test_faixa_por_integracao():
    y = np.linspace(-1.5, 2.5, 200001)
    ym = (y[1:] + y[:-1]) / 2
    for x, z in ((0.3, 1.0), (4.0, 2.0), (-1.5, 0.5)):
        n = np.sum(2 * 80 * z ** 3 / (math.pi * ((x - ym) ** 2 + z ** 2) ** 2)) * (y[1] - y[0])
        perto(float(K.faixa(x, z, -1.5, 2.5, 80)), n, 1e-6, "faixa")


def test_retangulo_por_integracao():
    n = 600
    g = lambda a, b: a + (np.arange(n) + .5) * (b - a) / n      # noqa: E731
    X, Y = np.meshgrid(g(-1, 3), g(-1.5, 1.5))
    for x, z in ((0.0, 1.0), (5.0, 2.0)):
        s = np.sum(3 * 50 * z ** 3 / (2 * math.pi * ((x - X) ** 2 + Y ** 2 + z ** 2) ** 2.5)) * 4 * 3 / n / n
        perto(float(K.retangular(x, np.array([z]), -1, 3, -1.5, 1.5, 50)[0]), s, 1e-4, "retângulo")


def test_geostatica():
    c = C.normalizar(copy.deepcopy(BASE))
    perto(K.geostatica(c, 0, [-5.0], c["na"])[0], 18 * 2 + 10 * 3, 1e-12, "geostática")


def test_metodos_com_carga_larga():
    """Carga muito larga: Δσ ≈ q em toda a camada. Compara a soma das fatias com a integral fechada feita aqui."""
    d = np.linspace(0, 8, 80001)
    d = (d[1:] + d[:-1]) / 2
    so = np.where(d < 2, 18 * d, 36 + 10 * (d - 2))
    q = np.array([float(K.faixa(0, z, -30, 30, 100)) for z in d[::50]])
    q = np.interp(d, d[::50], q)
    I = lambda f: float(np.mean(f) * 8)                          # noqa: E731
    r = (so + q) / so
    sp = 2 * so
    nen = np.where(so + q <= sp, .02 * np.log10(r), .02 * np.log10(2) + .2 * np.log10(np.maximum(so + q, sp) / sp)) / 1.9
    casos = {
        "eoed": ({}, I(q / 5000)),
        "eoed Edef": ({"eoed_modo": "Edef", "Edef": 4, "nu": .3}, I(q / (4000 / (1 - 2 * .09 / .7)))),
        "C": ({"C": 50}, I(np.log(r) / 50)),
        "C C10": ({"c_modo": "C10", "C10": 20}, I(np.log10(r) / 20)),
        "Cc": ({"Cc": .2, "e0": .9}, I(.2 / 1.9 * np.log10(r))),
        "nen": ({"Cc": .2, "e0": .9, "Cr": .02, "OCR": 2}, I(nen)),
        "soft": ({"lam": .05}, I(.05 * np.log(r))),
        "dmt": ({"M": 8}, I(q / 8000)),
        "janbu cohesive": ({"janbu": "cohesive", "m_j": 20}, I(np.log(r) / 20)),
        "janbu sand": ({"janbu": "sand", "m_j": 200}, I((np.sqrt(so + q) - np.sqrt(so)) / 1000)),
        "janbu cohesionless": ({"janbu": "cohesionless", "m_j": 200, "j": .5}, I(((so + q) ** .5 - so ** .5) / 10 / 100)),
        "janbu coarse": ({"janbu": "coarse", "m_j": 200}, I(q / 20000)),
    }
    for n, (solo, ref) in casos.items():
        s = centro(caso(solo, metodo=n.split()[0]))["etapas"][-1]["s"]
        perto(s, ref, 0.03, n)                                    # as fatias de 0,1 a 0,5 m explicam a diferença


def test_zonas():
    r = caso(incompressivel=None, etapas=[{"sobrecargas": [{"tipo": "strip", "x": -1, "l": 2, "q": 100}]}])
    f = centro(r)
    z = f["etapas"][-1]["zona"]
    i = np.searchsorted(f["d"], z) - 1
    assert f["etapas"][-1]["sz"][i] > f["lim"][i] and f["etapas"][-1]["sz"][i + 1] <= f["lim"][i + 1]
    r = caso(zona="estrutural")
    f = centro(r)
    e = f["etapas"][-1]
    perto(e["s"], float(np.sum(np.maximum(e["sz"] - .2 * f["so"], 0) / 5000 * f["h"])), 1e-9, "resistência estrutural")


def test_grau_de_adensamento():
    perto(K.grau(0.197, 0), 0.5, 2e-3, "U50")                     # valores clássicos de Terzaghi
    perto(K.grau(0.848, 0), 0.9, 2e-3, "U90")
    for Tv, Tc in ((.1, .3), (.5, .3)):                           # rampa = média de cargas instantâneas
        t = (np.arange(4000) + .5) / 4000 * Tc
        perto(K.grau(Tv, Tc), np.mean([K.grau(Tv - x, 0) for x in t]), 2e-3, "rampa")


def test_rebaixamento():
    r = caso(etapas=[{"na": -5}])
    f = centro(r)
    i = np.searchsorted(-f["zm"], 6)
    perto(f["etapas"][-1]["sz"][i], 3 * (18 - 10), 1e-9, "rebaixar 3 m troca γ' por γ")


def test_manual_11():
    r = K.calcular(C.ler(RAIZ / "exemplos" / "aterro_argila_mole.json"))
    perto(r["etapas"][-1]["s_max"] * 1000, 351.2, 0.01, "manual 11 do GEO5, total")
    perto(r["etapas"][-2]["s_max"] * 1000, 311.7, 0.01, "manual 11 do GEO5, 10 anos")


def test_entrada_incompleta():
    for tira in ("Eoed", "gamma"):
        c = copy.deepcopy(BASE)
        del c["camadas"][0][tira]
        try:
            C.normalizar(c)
        except C.ErroCaso:
            continue
        raise AssertionError(f"aceitou o caso sem {tira}")


def test_drenos_verticais_por_conta_direta():
    e = json.loads((RAIZ / "exemplos" / "aterro_argila_mole.json").read_text(encoding="utf-8"))
    e["etapas"][0]["drenos"] = [{"malha": "triangular", "tipo": "geodreno", "x": -10, "l": 20, "z": 0, "lp": 4.5, "b": 1.5, "bp": 0.1, "tp": 4}]
    c = C.normalizar(e)
    w = K.tempo_adensamento(c, 0.0)
    q, cv = w["drenos"][0], 1e-5 * 1000 / 10
    dw, de = 2 * 0.104 / math.pi, 1.05 * 1.5
    n = de / dw
    F = n * n / (n * n - 1) * math.log(n) - (3 * n * n - 1) / (4 * n * n)
    uh = 1 - math.exp(-8 * cv * 100 / de ** 2 / F)
    assert q["lamb"] == 1 and abs(K.grau_dreno(w, q, 100) - uh) < 1e-12
    uv = K.grau(cv * 100 / 2.25 ** 2, 0)
    assert abs(K.grau_total(w, 100, 0, 0) - (1 - (1 - uv) * (1 - uh))) < 1e-12
    e["etapas"][0]["drenos"][0]["lp"] = 2.25                       # meia camada: média entre com e sem dreno
    w = K.tempo_adensamento(C.normalizar(e), 0.0)
    assert abs(K.grau_total(w, 100, 0, 0) - (0.5 * (1 - (1 - uv) * (1 - uh)) + 0.5 * uv)) < 1e-12


def test_secundario_so_do_calculo_manual():
    e = json.loads((RAIZ / "exemplos" / "aterro_argila_mole.json").read_text(encoding="utf-8"))
    b = K.calcular(C.normalizar(e))["etapas"][-1]
    e["secundario"] = {"ativo": True, "tp": 1000, "ts": 10000}
    e["camadas"][0]["Ca"], e["camadas"][1]["Ca"] = 0.01, 0
    r = K.calcular(C.normalizar(e))["etapas"][-1]
    assert abs(r["s_max"] - b["s_max"] - 0.01 * 4.5) < 2e-3 and abs(r["s_geo5"] - b["s_geo5"]) < 1e-9


def test_etapas_do_manual_11_como_o_geo5():
    """GEO5 2024 rodado neste computador: 29,2; 113,7; 311,7 e 350,7 mm."""
    e = json.loads((RAIZ / "exemplos" / "aterro_argila_mole.json").read_text(encoding="utf-8"))
    r = K.calcular(C.normalizar(e))["etapas"][1:]
    for q, g in zip(r, (29.2, 113.7, 311.7, 350.7)):
        assert abs(q["s_geo5"] * 1000 / g - 1) < 0.005


def test_dados_para_o_app_de_taludes():
    from recalque import taludes
    ler = lambda n: K.dados_talude(C.normalizar(json.loads((RAIZ / "exemplos" / f"{n}.json").read_text(encoding="utf-8"))))
    p = taludes.projeto(ler("aterro_argila_mole_drenos"), "x")
    assert (p["H"], p["n_unico"], p["q"], p["zw_pe"], p["zw_crista"]) == (3.0, 2.0, 0.0, 0.0, 3.0)
    assert [(q["espessura"], q["gamma_sat"], q["c"], q["phi"]) for q in p["camadas"][:3]] == [(3.0, 19.0, None, None), (4.0, 15.0, None, 0.0), (4.0, 15.0, None, 0.0)]
    assert abs(sum(q["espessura"] for q in p["camadas"]) - p["H"] * (1 + p["k_fundo"])) < 1e-6
    assert taludes.projeto(ler("bermas_e_sobrecarga"))["q"] == ""


def test_exemplos_como_no_geo5():
    """GEO5 2024 rodado pelo programa em 25/12/2026: recalque (mm) e zona de influência (m) da última etapa."""
    for nome, s, zona in (("bermas_e_sobrecarga", 850.8, 12.0), ("placa_e_faixa_janbu", 208.7, 17.06)):
        q = K.calcular(C.normalizar(json.loads((RAIZ / "exemplos" / f"{nome}.json").read_text(encoding="utf-8"))))["etapas"][-1]
        assert abs(q["s_geo5"] * 1000 / s - 1) < 0.002 and abs(q["zona_geo5"] - zona) < 0.05


def test_sigma_p_menor_que_a_tensao_inicial():
    """No manual o trecho é normalmente adensado; o GEO5 soma Cr·log(σp/σor), negativo, e Cc até σor."""
    s = {"Cc": 0.8, "Cr": 0.1, "e0": 2.0, "sigma_p": 26.0}
    a, g = (K.deformacao("nen", s, 40.0, 50.0, v) for v in (False, True))
    assert abs(a - 0.8 / 3 * math.log10(90 / 40)) < 1e-12
    assert abs(g - (0.1 * math.log10(26 / 40) + 0.8 * math.log10(90 / 26)) / 3) < 1e-12


def test_carga_em_linha_e_o_limite_da_faixa_estreita():
    z = np.array([0.5, 1.0, 3.0])
    assert np.allclose(K.linear(0.7, z, 0.0, 50.0), K.faixa(0.7, z, -0.005, 0.005, 5000.0), rtol=1e-3)


def caso_drenos(**o):
    e = json.loads((RAIZ / "exemplos" / "aterro_argila_mole_drenos.json").read_text(encoding="utf-8"))
    return {**e, "otimizador": o}


def test_otimizador_repete_o_calculo_do_caso():
    """Sem sobrecarga e com os drenos do caso, o residual no prazo é a verificação "recalque depois da etapa 4" do cálculo manual."""
    from recalque import otimizador as O
    e = caso_drenos(prazo=730, residual=160, b_min=1.5, b_max=1.5)
    q = O.buscar(e)["aprovadas"][0]
    v = next(v["valor"] for v in K.calcular(C.normalizar(e))["verificacoes"] if v["id"] == "pos")
    assert abs(q["residual"] - v) < 1e-6
    assert abs(q["dreno_m"] - 24 / (3 ** 0.5 / 2 * 1.5 ** 2) * 8) < 1e-9


def test_otimizador_sobrecarga_e_escolhas():
    from recalque import otimizador as O
    f = dict(prazo=240, residual=160, b_min=1, b_max=2, b_passo=0.5, hs_min=0, hs_max=2, hs_passo=1)
    r = O.buscar(caso_drenos(**f, preco_dreno=8, preco_sobrecarga=40))
    ap, esc = r["aprovadas"], r["escolhas"]
    assert 0 < len(ap) < r["combinacoes"] == 9 and all(q["residual"] <= 160 and q["dias"] <= 240 for q in ap)
    assert esc["economica"]["custo"] == min(q["custo"] for q in ap) and abs(esc["conservadora"]["folga"] - max(q["folga"] for q in ap)) < 1e-6
    assert len({(q["b"], q["hs"]) for q in esc.values()}) == len(esc)
    # trapézio de base 12 m e taludes 1:2 com 1 m de altura
    assert abs(next(q["sobrecarga_m3"] for q in ap if q["hs"] == 1) - 10.0) < 1e-9
    # sem preço não há opção econômica, só consumo
    s = O.buscar(caso_drenos(**f))
    assert "economica" not in s["escolhas"] and s["faltam_precos"] == ["preco_dreno", "preco_sobrecarga"]
    # mais sobrecarga ou menos espaçamento nunca aumentam o residual
    est = O.Estudo(C.normalizar(caso_drenos()), False)
    res = lambda hs, b: est.residual(est.tempos(O.com_drenos(est.c, b, None)), est.carregar(hs)[0], 240)[0]
    assert res(2, 1.5) <= res(1, 1.5) <= res(0, 1.5) and res(0, 1) <= res(0, 1.5) <= res(0, 2)
    # a sobrecarga que não cabe na crista fica fora; faixa que falta vira erro
    assert O.com_sobrecarga(est.c, 3.0)[0] is None
    for ruim in (dict(prazo=240, residual=160), dict(f, prazo=None), dict(f, prazo=50), dict(f, b_passo=None)):
        try:
            O.buscar(caso_drenos(**ruim))
        except C.ErroCaso:
            continue
        raise AssertionError(ruim)


def test_sobrecarga_temporaria_igual_ao_aterro_digitado_mais_alto():
    """O aterro com a sobrecarga dá o mesmo recalque que o mesmo desenho digitado como um aterro só."""
    from recalque import otimizador as O
    e = caso_drenos()
    d, _ = O.com_sobrecarga(C.normalizar(e), 1.5)
    e["etapas"][0]["aterro"] = {"solo": "Aterro", "forma": "pontos", "pontos": [[-12, 0], [-6, 3], [-3, 4.5], [3, 4.5], [6, 3], [12, 0]]}
    u = C.normalizar(e)
    for x in (0.0, 6.0, 9.0):
        a, b = (K.analisar_furo(q, x)["etapas"][2]["s"] for q in (d, u))
        assert abs(a - b) < 1e-9


def test_sobrecarga_temporaria_no_app_de_taludes():
    from recalque import otimizador as O
    t = K.dados_talude(O.com_sobrecarga(C.normalizar(caso_drenos()), 1.5, topo=True)[0])
    assert abs(t["H"] - 4.5) < 1e-9 and abs(t["n"] - 2) < 1e-9 and t["camadas"][0]["h"] == t["H"]


if __name__ == "__main__":
    ruim = 0
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            try:
                f()
                print("ok   ", n)
            except AssertionError as e:
                ruim += 1
                print("FALHA", n, e)
    sys.exit(bool(ruim))
