"""Compara o cálculo manual com o relatório do GEO5 Settlement, etapa por etapa."""
from __future__ import annotations

from .calculo import calcular, camadas_sob_pre, z_em
from .croquis import br

TOL_S = 0.05            # 5 % no recalque
TOL_MM = 1.0            # ou 1 mm, para recalques muito pequenos (o GEO5 escreve com uma casa)
TOL_Z = 0.05            # 5 % na zona de influência
TOL_ZM = 0.30           # ou 0,30 m: o GEO5 arredonda a zona para a fatia


FUROS_GEO5 = {"padrao": "exact", "n": 20, "refino": [[0, .1], [2, .3], [5, .5], [10, 2], [30, 10]]}          # Layout and refinement of holes: standard


def comparar(c, r, geo):
    linhas, manual = [], r["etapas"][-1]["s_max"]
    outros = c["furos"] != FUROS_GEO5
    if outros:                                             # o programa roda o GEO5 com os furos padrão dele: compara com os mesmos
        r = calcular({**c, "furos": FUROS_GEO5})

    def por(nome, a, g, casas, tol, minimo):
        dif = a - g
        ok = abs(dif) <= max(tol * abs(g), minimo)
        rel = f"{100 * dif / g:+.1f} %".replace(".", ",") if abs(g) > 1e-9 else "–"
        linhas.append({"nome": nome, "app": a, "geo5": g, "casas": casas, "dif": dif, "ok": ok, "txt": rel})

    # com base incompressível em profundidade variável, a zona máxima dos dois não é do mesmo furo: só o recalque é comparado
    fundos = {round(f["zt"] - z_em(c["incompressivel"], f["x"]), 2) for f in r["furos"]} if c["incompressivel"] else set()
    for q in r["etapas"][1:]:
        g = geo["etapas"].get(q["n"])
        if g is None:
            continue
        por(f"Recalque máximo, etapa {q['n']} (mm)", q["s_geo5"] * 1000, g["s"], 1, TOL_S, TOL_MM)
        if g["zona"] is not None and len(fundos) < 2:
            por(f"Zona de influência, etapa {q['n']} (m)", q["zona_geo5"], g["zona"], 2, TOL_Z, TOL_ZM)
    nota = (f"Tolerância de 5 % (ou 1 mm no recalque e 0,30 m na zona). Para comparar conta com conta, esta coluna toma σz no topo de cada fatia, como o GEO5. O resto da memória toma σz no meio da fatia, que é mais exato, e dá {br(manual * 1000, 1)} mm na última etapa.")
    if outros:
        nota += " O GEO5 rodou com os furos e as fatias padrão dele, e esta coluna também; o resto da memória usa os do caso."
    if len(fundos) > 1:
        nota += " A zona de influência ficou fora: a base incompressível está a profundidades diferentes ao longo do terreno, e o GEO5 dá um só valor, sem dizer de que furo."
    if c["adensamento"]:
        nota += " No adensamento, esta comparação soma 6 termos da série, como o GEO5; a memória soma 400, e a diferença só aparece em tempos curtos."
    if c["secundario"] and c["metodo"] != "nen":
        nota += " O recalque secundário ficou fora: neste método o GEO5 não o calcula."
    sob = camadas_sob_pre(c, r)
    if sob:
        nota += " Em " + " e ".join(q[0] for q in sob) + ", σp é menor que a tensão inicial σor em parte da camada. O GEO5 soma recalque nesse trecho e o valor do app nesta tabela repete a conta dele; o resto da memória trata o trecho como normalmente adensado. Para os dois ficarem iguais, divida a camada."
    if c["secundario"] and c["adensamento"] and c["metodo"] == "nen":
        nota += " Entre tp e ts o GEO5 faz o secundário crescer em linha reta, e esta tabela também; o resto da memória usa o logaritmo do tempo."
    faltam = [q["n"] for q in r["etapas"][1:] if q["n"] not in geo["etapas"]]
    fora = [x["nome"] for x in linhas if not x["ok"]] + [f"etapa {n} sem resultado no relatório" for n in faltam]
    return {"linhas": linhas, "nota": nota, "confere": bool(linhas) and not fora, "fora": fora}
