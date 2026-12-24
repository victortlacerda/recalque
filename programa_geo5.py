"""Recalque do terreno: cálculo manual, conferência no GEO5 2024 (Settlement) e memória de cálculo.

    python programa_geo5.py                                interface no navegador (recomendado)
    python programa_geo5.py --caso x.json                  roda um caso: cálculo manual, GEO5 e memória
    python programa_geo5.py --caso x.json --sem-geo5       só o cálculo manual e a memória
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--caso")
    ap.add_argument("--sem-geo5", action="store_true")
    ap.add_argument("--porta", type=int, default=8800)
    ap.add_argument("--geo5", help="pasta do GEO5 2024 (padrão: Desktop\\GEO5 2024 EN)")
    ap.add_argument("--sem-navegador", action="store_true")
    a = ap.parse_args()
    if a.caso:
        from recalque import fluxo
        r = fluxo.executar(a.caso, geo5=not a.sem_geo5, pasta_exe=a.geo5)
        print(f"Recalque máximo: {r['recalque_mm']:.1f} mm")
        return 0 if r["ok"] and (not r["comparacao"] or r["comparacao"]["confere"]) else 2
    from recalque.servidor import servir
    servir(a.porta, abrir=not a.sem_navegador)


if __name__ == "__main__":
    sys.exit(main())
