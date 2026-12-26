"""Servidor local da interface (http://127.0.0.1:porta). Só atende o próprio computador."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import calculo, caso as C, fluxo, otimizador, taludes

RAIZ = Path(__file__).resolve().parent.parent
INTERFACE = RAIZ / "interface"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".png": "image/png",
         ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         ".json": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8"}
ESTADO = {"rodando": False, "log": [], "resultado": None, "erro": None}
TRAVA = threading.Lock()


def limpo(o):
    """JSON não tem infinito: vira null."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {str(k): limpo(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpo(v) for v in o]
    return o.item() if hasattr(o, "item") else o


def catalogo():
    return {"metodos": C.METODOS, "zonas": C.ZONAS, "janbu": C.JANBU, "sobrecargas": C.SOBRECARGAS, "drenagem": C.DRENAGEM, "malhas": C.MALHAS, "drenos": C.DRENOS, "taludes": (taludes.PASTA / "talude" / "servidor.py").is_file()}


def croqui(caso):
    """Geometria pronta para o desenho e a vista 3D, com as medidas que dá para digitar na figura."""
    c = C.normalizar(caso)
    return {"x_min": c["x_min"], "x_max": c["x_max"], "terreno": c["terreno"], "na": c["na"], "inc": c["incompressivel"],
            "camadas": [{"nome": s["nome"], "base": s.get("base")} for s in c["camadas"]],
            "etapas": [{"n": e["n"], "aterros": [{**a, "nome": c["solos_aterro"][a["solo"]]["nome"]} for a in e["aterros"]], "sobrecargas": e["sobrecargas"], "drenos": e["drenos"], "superficie": e["superficie"]} for e in c["etapas"]]}


def resumo(caso):
    c = C.normalizar(caso)
    r = calculo.calcular(c)
    f = r["furos"][r["etapas"][-1]["k_max"]]
    e = f["etapas"][-1]
    z = max(1.35 * e["zona"], 0.5)
    k = [i for i, p in enumerate(f["zt"] - f["zm"]) if p <= z]
    return {"t95": calculo.tempo_para(c, r) if c["adensamento"] else None, "taludes": calculo.dados_talude(c), "sob_pre": calculo.camadas_sob_pre(c, r), "ok": r["ok"], "xs": r["xs"], "verificacoes": r["verificacoes"],
            "etapas": [{q: t[q] for q in ("n", "nome", "s", "s_max", "x_max", "zona_max", "zona", "U", "s_sec2")} for t in r["etapas"]],
            "furo": {"x": f["x"], "p": [float(f["zt"] - f["zm"][i]) for i in k], "so": [float(f["so"][i]) for i in k], "sz": [float(e["sz"][i]) for i in k],
                     "lim": [float(f["lim"][i]) for i in k], "zona": e["zona"]}}


def abrir_taludes(projeto):
    subprocess.Popen([sys.executable, taludes.__file__], cwd=taludes.PASTA, env={**os.environ, taludes.VARIAVEL: json.dumps(projeto)},
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def _rodar(d):
    try:
        r = fluxo.executar(d["caso"], geo5=bool(d.get("geo5")), formatos=d.get("formatos") or ("pdf", "docx"),
                           log=lambda s: ESTADO["log"].append(str(s)))
        base = Path(r["pasta"])
        ESTADO["resultado"] = {"ok": r["ok"], "pasta": r["pasta"], "comparacao": r["comparacao"],
                               "arquivos": {k: f"/resultados/{base.name}/{Path(v).name}" for k, v in r["arquivos"].items()}}
    except Exception as e:  # noqa: BLE001
        ESTADO["erro"] = str(e)
        if not isinstance(e, C.ErroCaso):
            ESTADO["log"].append(traceback.format_exc())
    finally:
        ESTADO["rodando"] = False


class Tratador(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _enviar(self, b, tipo, cod=200):
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _json(self, obj, cod=200):
        self._enviar(json.dumps(limpo(obj), ensure_ascii=False, default=str).encode("utf-8"), TIPOS[".json"], cod)

    def _local(self):
        """Só pedidos feitos ao próprio endereço local (impede outra página de usar o servidor)."""
        h = (self.headers.get("Host") or "").split(":")[0]
        o = self.headers.get("Origin")
        return h in ("127.0.0.1", "localhost") and (not o or urlparse(o).hostname in ("127.0.0.1", "localhost"))

    def do_GET(self):
        if not self._local():
            return self.send_error(403)
        u = unquote(urlparse(self.path).path)
        if u == "/api/catalogo":
            return self._json(catalogo())
        if u == "/api/exemplos":
            return self._json([{"nome": p.stem, "caso": json.loads(p.read_text(encoding="utf-8"))} for p in sorted((RAIZ / "exemplos").glob("*.json"))])
        if u == "/api/estado":
            return self._json(ESTADO)
        raiz, rel = (fluxo.RESULTADOS, u[len("/resultados/"):]) if u.startswith("/resultados/") else (INTERFACE, u.strip("/") or "index.html")
        arq = (raiz / rel).resolve()
        if arq.is_relative_to(raiz.resolve()) and arq.is_file() and arq.suffix in TIPOS:
            return self._enviar(arq.read_bytes(), TIPOS[arq.suffix])
        self.send_error(404)

    def do_POST(self):
        if not self._local():
            return self.send_error(403)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            u = urlparse(self.path).path
            if u == "/api/croqui":
                return self._json(croqui(d["caso"]))
            if u == "/api/calcular":
                return self._json(resumo(d["caso"]))
            if u == "/api/taludes":
                if not (taludes.PASTA / "talude" / "servidor.py").is_file():
                    return self._json({"erro": "O app estabilidade-taludes não está na pasta ao lado desta"}, 404)
                c = C.normalizar(d["caso"])
                if d.get("sobrecarga_temporaria"):               # opção do otimizador: a ruptura é verificada com a altura toda
                    c = otimizador.com_sobrecarga(c, C.num(d, "sobrecarga_temporaria", "sobrecarga temporária", positivo=True), topo=True)[0]
                    if c is None:
                        return self._json({"erro": "A sobrecarga não cabe na crista"}, 400)
                t = calculo.dados_talude(c)
                if not t:
                    return self._json({"erro": "Este caso não tem aterro"}, 400)
                abrir_taludes(taludes.projeto(t, d["caso"].get("nome") or ""))
                return self._json({"ok": True})
            if u == "/api/otimizar":
                return self._json(otimizador.buscar(d["caso"]))
            if u == "/api/executar":
                C.normalizar(d["caso"])
                with TRAVA:
                    if ESTADO["rodando"]:
                        return self._json({"erro": "Já há um cálculo rodando"}, 409)
                    ESTADO.update(rodando=True, log=[], resultado=None, erro=None)
                threading.Thread(target=_rodar, args=(d,), daemon=True).start()
                return self._json({"ok": True})
        except (C.ErroCaso, KeyError, ValueError, TypeError, ArithmeticError) as e:
            return self._json({"erro": str(e)}, 400)
        self.send_error(404)


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False            # no Windows, True deixaria dois programas na mesma porta


def servir(porta=8800, abrir=True):
    for p in range(porta, porta + 20):         # outro programa pode estar usando a porta: tenta a seguinte
        try:
            srv = Servidor(("127.0.0.1", p), Tratador)
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"As portas {porta} a {porta + 19} estão em uso. Rode com --porta outro número.")
    url = f"http://127.0.0.1:{p}/"
    print(f"Recalque: {url} (feche esta janela para encerrar)", flush=True)
    if abrir:
        webbrowser.open(url)
    srv.serve_forever()
