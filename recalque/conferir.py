"""Compara o cálculo manual com o relatório do GEO5 Settlement, etapa por etapa."""
from __future__ import annotations

TOL_S = 0.05            # 5 % no recalque
TOL_MM = 1.0            # ou 1 mm, para recalques muito pequenos (o GEO5 escreve com uma casa)
TOL_Z = 0.05            # 5 % na zona de influência
TOL_ZM = 0.30           # ou 0,30 m: o GEO5 arredonda a zona para a fatia


def comparar(c, r, geo):
    linhas = []

    def por(nome, a, g, casas, tol, minimo):
        dif = a - g
        ok = abs(dif) <= max(tol * abs(g), minimo)
        rel = f"{100 * dif / g:+.1f} %".replace(".", ",") if abs(g) > 1e-9 else "–"
        linhas.append({"nome": nome, "app": a, "geo5": g, "casas": casas, "dif": dif, "ok": ok, "txt": rel})

    for q in r["etapas"][1:]:
        g = geo["etapas"].get(q["n"])
        if g is None:
            continue
        por(f"Recalque máximo, etapa {q['n']} (mm)", q["s_geo5"] * 1000, g["s"], 1, TOL_S, TOL_MM)
        if g["zona"] is not None:
            por(f"Zona de influência, etapa {q['n']} (m)", q["zona_max"], g["zona"], 2, TOL_Z, TOL_ZM)
    nota = "Tolerância de 5 % (ou 1 mm no recalque e 0,30 m na zona)."
    if c["adensamento"]:
        nota += " No adensamento, esta comparação soma 6 termos da série, como o GEO5; o resto da memória soma 400, e a diferença só aparece em tempos curtos."
    if c["secundario"] and c["metodo"] != "nen":
        nota += " O recalque secundário ficou fora: neste método o GEO5 não o calcula."
    faltam = [q["n"] for q in r["etapas"][1:] if q["n"] not in geo["etapas"]]
    fora = [x["nome"] for x in linhas if not x["ok"]] + [f"etapa {n} sem resultado no relatório" for n in faltam]
    return {"linhas": linhas, "nota": nota, "confere": bool(linhas) and not fora, "fora": fora}
