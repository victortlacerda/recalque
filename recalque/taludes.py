"""Abre o app de estabilidade de taludes (pasta vizinha) já preenchido com o aterro deste caso.

Nada é gravado nem alterado na pasta do app de taludes: este arquivo carrega o servidor dele e troca só os valores
iniciais do formulário. A resistência (c' e φ') fica em branco para o usuário; na argila mole φ' entra 0 e falta só Su em c'.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parents[2] / "estabilidade-taludes"
VARIAVEL = "RECALQUE_TALUDE"


def projeto(t, nome=""):
    """Dados de calculo.dados_talude no formato do projeto do app de taludes."""
    H = round(t["H"], 3)
    fundo, cams = 0.0, []
    for q in t["camadas"]:
        h = q["h"] if q["h"] is not None else H + t["k_fundo"] * H - fundo       # a última segue até o fundo do modelo
        fundo += h
        cams.append({"nome": q["nome"], "espessura": round(h, 3), "gamma": q["gamma"], "gamma_sat": q["gamma_sat"],
                     "c": None, "phi": 0.0 if q["mole"] else None, "E": None, "nu": None, "NSPT": None})
    n = round(t["n"], 3)
    p = {"nome": f"Ruptura do aterro: {nome}" if nome else "Ruptura do aterro", "obs": "Geometria, camadas, pesos e nível d'água trazidos do app de recalque.",
         "H": H, "n_unico": n, "hb_unico": 0.0, "v_n": str(n), "v_hb": "0", "camadas": cams, "sondagem": [], "k_fundo": t["k_fundo"],
         "k_frente": round(min(10.0, max(0.5, t["k_frente"])), 2), "k_tras": round(min(10.0, max(0.5, t["k_tras"])), 2),
         "q": "" if t["sobrecarga"] else 0.0}                                   # com sobrecarga no caso, o valor equivalente na crista é do usuário
    if t["na_pe"] is None:
        p["na_modo"] = "sem NA"
    else:
        z = round(max(0.0, t["na_pe"]), 3)
        p.update(na_modo="com NA", zw_pe=z, zw_crista=round(H + z, 3))
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8777)
    ap.add_argument("--sem-navegador", action="store_true")
    a = ap.parse_args()
    dados = json.loads(os.environ[VARIAVEL])
    sys.path[0] = str(PASTA)
    from talude import entrada as E
    from talude.servidor import servir
    original = E.esquema

    def esquema(programa):
        e = original(programa)
        e["padrao"] = {**e["padrao"], **dados, "origem": E.NATURAL, "modo": E.UNICA}      # aterro: sem escavação; uma geometria só
        return e
    E.esquema = esquema
    servir("geo5", a.porta, abrir=not a.sem_navegador)


if __name__ == "__main__":
    main()
