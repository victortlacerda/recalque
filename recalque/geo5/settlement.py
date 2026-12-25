"""GEO5 Settlement: leva o caso, calcula e lê o relatório.

1. Slope Stability: File > Import (perfil_xml.py) e Edit > Copy data: interfaces, solos básicos, água e configuração;
2. Settlement: Edit > Paste data into new project. Só a etapa 1 vai na colagem;
3. na tela: adensamento, solos, base incompressível, etapas, aterros, sobrecargas, água e tempos;
4. Analysis de cada etapa e File > Print document em texto."""
from __future__ import annotations

import re
import time
from pathlib import Path

from pywinauto.controls.hwndwrapper import InvalidWindowHandle

from ..caso import GAMA_W
from . import driver as G, perfil_xml, trava
from .foto import foto

ETAPA1 = ["Project", "Settings", "Interfaces", "Incompressible subsoil", "Soils", "Assign", "Surcharge", "Vertical drains", "Water", "Stage settings", "Analysis"]
ETAPA2 = ["Embankment", "Earth cut", "Assign", "Surcharge", "Vertical drains", "Water", "Analysis"]
POISSON = 0.30         # o GEO5 exige ν no quadro do solo mesmo com Eoed informado; nesse modo ele não entra no recalque


def _n(v):
    return f"{v:.10g}".replace(".", ",") if abs(v) >= 1e-4 or v == 0 else f"{v:.12f}".rstrip("0").replace(".", ",")


class Tela:
    def __init__(self, g, adensar):
        self.g, self.adensar = g, adensar
        self.dest, self.nome = None, ""
        self.n = 1

    # -------------------------------------------------------------- leitura da tela
    def visiveis(self, classe=None, dentro=None):
        for k in range(6):
            try:
                return [c for c in (dentro or self.g.main).descendants() if (classe is None or c.class_name() == classe) and c.is_visible()]
            except InvalidWindowHandle:                  # o GEO5 recria os controles enquanto a lista é lida
                if k == 5:
                    raise
                time.sleep(0.4)

    def espera(self, f, oque, t=12):
        t0 = time.time()
        while time.time() - t0 < t:
            try:
                r = f()
            except InvalidWindowHandle:
                r = None
            if r:
                return r
            time.sleep(0.2)
        raise G.ErroGeo5(f"O Settlement não mostrou: {oque}")

    def painel(self):
        for c in self.visiveis("TEnvToolPane"):
            r = c.rectangle()
            if r.left < 20 and r.top > 400:
                return c
        return None

    def botao(self, texto, dentro=None, classe="TEnvButton"):
        return next((c for c in self.visiveis(classe, dentro) if c.window_text().replace("&", "").strip().startswith(texto)), None)

    def clicar(self, texto, dentro=None, classe="TEnvButton"):
        self.espera(lambda: self.botao(texto, dentro, classe), f"botão {texto}").click()
        time.sleep(0.6)

    def janela(self, classe):
        w = self.espera(lambda: self.g._visivel(classe), classe)
        time.sleep(0.4)
        return w

    def erro(self):
        m = self.g._visivel("TMsgBox")
        if m is not None:
            arq = self.dest / "mensagem_geo5.png" if self.dest else None
            if arq:
                foto(m.handle, arq)
            self.g._responder(m, ("OK",))
            raise G.ErroGeo5(f"O GEO5 mostrou uma mensagem no quadro {self.nome}, etapa {self.n}" + (f"; veja {arq}" if arq else ""))

    # -------------------------------------------------------------- navegação
    def quadro(self, nome):
        ordem = [q for q in (ETAPA1 if self.n == 1 else ETAPA2) if self.adensar or q != "Vertical drains"]
        self.nome = nome
        for _ in range(3):
            if not self.g._menu(["%i"], self.g._popup_aberto):
                raise G.ErroGeo5(f"O menu Input não abriu ({nome})")
            self.g.main.type_keys("{DOWN}" * (ordem.index(nome) + 1) + "{ENTER}", set_foreground=True)
            t0 = time.time()
            while time.time() - t0 < 6:
                time.sleep(0.4)
                self.erro()
                p = self.painel()
                if p is not None and p.window_text() == nome:
                    time.sleep(0.4)
                    return p
        raise G.ErroGeo5(f"O quadro {nome} do Settlement não abriu")

    def etapa(self, n):
        self.g.etapa(n)
        self.n = n

    def nova_etapa(self):
        from pywinauto.keyboard import send_keys
        antes = self.n
        pane = next(c for c in self.visiveis("TEnvToolPane") if c.window_text() == "Stage")
        for _ in range(3):
            self.g.main.set_focus()
            pane.click(coords=(38, 12))
            time.sleep(0.8)
            if self.g._popup_aberto():
                send_keys("a")                        # Add a new construction stage (to the end)
                time.sleep(1.5)
                self.g._esperar_pronto()
                self.n = antes + 1
                return
        raise G.ErroGeo5("O menu de nova etapa do Settlement não abriu")

    # -------------------------------------------------------------- entrada
    def digitar(self, campo, v):
        s = v if isinstance(v, str) else _n(v)
        for k in range(4):
            campo.set_focus()
            time.sleep(0.15)
            campo.type_keys("{HOME}+{END}{DEL}^a{BACKSPACE}" + s + "{TAB}", set_foreground=True, with_spaces=True)
            time.sleep(0.35)
            x = self.lido(campo)
            if isinstance(v, str):
                if x == v:
                    return
            elif x is not None and abs(x - v) <= max(0.006, 0.006 * abs(v)) and (v == 0 or x != 0):
                return
            if k:
                self.erro()
        raise G.ErroGeo5(f"O GEO5 ficou com {campo.parent().window_text()!r} num campo em que o app digitou {s} ({self.nome})")

    @staticmethod
    def lido(campo):
        t = campo.parent().window_text()
        try:
            return float(t.replace(".", "").replace(",", "."))
        except ValueError:
            return t if t else None

    def campos(self, dentro):
        return sorted(self.visiveis("TEnvTextInputControl", dentro), key=lambda c: (c.rectangle().top // 12, c.rectangle().left))

    def escolher(self, lista, k):
        lista.set_focus()
        time.sleep(0.2)
        for t in ["{HOME}"] + ["{DOWN}"] * k:
            lista.type_keys(t, set_foreground=False)
            time.sleep(0.3)
        time.sleep(0.5)

    def pontos(self, pts):
        self.clicar("Add points textually")
        w = self.janela("TGeo2DDlgGBoundary")
        for x, z in pts:
            f = self.campos(w)
            self.digitar(f[0], x)
            self.digitar(f[1], z)
            self.botao("Add", w).click()
            time.sleep(0.7)
            self.erro()
        self.botao("Cancel", w).click()
        time.sleep(0.7)
        self.clicar("OK\r")
        time.sleep(0.8)
        self.erro()

    def grupo(self, w, titulo):
        return next((c for c in self.visiveis("TEnvGroupBox", w) if c.window_text() == titulo), None)


# ------------------------------------------------------------------ quadros
def base_incompressivel(t, c):
    p = t.quadro("Incompressible subsoil")
    barra = t.visiveis("TEnvToolScroller", p)[0]
    barra.click(coords=(60, 10))                       # Input incompressible subsoil: botão desenhado na barra
    t.pontos(c["incompressivel"])


def adensamento(t):
    t.quadro("Settings")
    if t.botao("Perform consolidation analysis", classe="TEnvCheckBox") is None:
        raise G.ErroGeo5("O quadro Settings não tem a opção Perform consolidation analysis")
    t.clicar("Perform consolidation analysis", classe="TEnvCheckBox")


def atribuir(t, area, solo):
    """Quadro Assign: na linha da área, a lista começa em (not assigned) e segue a ordem dos solos."""
    t.quadro("Assign")
    g = t.espera(lambda: t.visiveis("TEnvDataGrid"), "a tabela do quadro Assign")[0]
    g.set_focus()
    time.sleep(0.3)
    g.click(coords=(60, 24 + 19 * area))
    time.sleep(0.4)
    for k in ["%{DOWN}", "{HOME}"] + ["{DOWN}"] * (solo + 1) + ["{ENTER}"]:
        g.type_keys(k, set_foreground=True)
        time.sleep(0.35)


def aterro(t, a, n_camadas):
    t.quadro("Embankment")
    t.clicar("Add interface")
    t.pontos(a["pontos"])
    atribuir(t, 0, n_camadas + a["solo"])


def solos(t, c):
    """Quadro Soils: completa cada solo colado com o que o Settlement pede no método escolhido."""
    todos = [(s, True) for s in c["camadas"]] + [(s, False) for s in c["solos_aterro"]]
    t.quadro("Soils")
    for i, (s, camada) in enumerate(todos):
        g = t.visiveis("TEnvSelectionGrid")[0]
        g.set_focus()
        time.sleep(0.2)
        g.type_keys("{HOME}" + "{DOWN}" * i)
        time.sleep(0.6)
        t.clicar(f"Edit No. {i + 1}")
        w = t.janela("TG5SoilDlgSoil")
        try:                                                 # os campos podem demorar a encher
            t.espera(lambda: s["nome"] in [x.window_text() for x in t.visiveis("TEnvTextInputEx", w)], "nome do solo", 5)
        except G.ErroGeo5:
            vistos = [x.window_text() for x in t.visiveis("TEnvTextInputEx", w)]
            raise G.ErroGeo5(f"O quadro do solo {i + 1} não é o do solo {s['nome']}; ele mostra {vistos}") from None
        preencher_solo(t, w, c, s, camada)
        next(b for b in t.visiveis("TEnvButton", w) if b.window_text().replace("&", "").strip() == "OK").click()     # "OK +" passa ao solo seguinte
        time.sleep(1.0)
        t.erro()
        t.espera(lambda: t.g._visivel("TG5SoilDlgSoil") is None, f"o fim da edição do solo {s['nome']}")


JANBU = ["cohesionless", "coarse", "sand", "oc_sand", "cohesive", "oc_cohesive"]          # ordem da lista Type of soil
SIGMA_P_NORMAL = 1.0   # OCR = 1: o GEO5 só pede σp e aplica a fórmula de dois trechos mesmo com σp < σor. Com Cr = Cc (ou mr = m) σp sai da conta

CA_ZERO = 1e-6         # Cα = 0 (camada sem secundário): o GEO5 recusa zero; este é o menor valor que o campo dele mostra


def _listas(t, g):
    return sorted(t.visiveis("TEnvDropDown", g), key=lambda x: x.rectangle().top)


def _sigma_p(s):
    if "sigma_p" in s:
        return s["sigma_p"]
    if s["OCR"] == 1:
        return SIGMA_P_NORMAL
    raise G.ErroGeo5(f"{s['nome']}: o GEO5 só recebe a tensão de pré-adensamento σp em kPa, uma por solo. Troque o OCR por σp, ou divida a camada")


def _valores(t, w, titulo, v):
    f = t.campos(t.grupo(w, titulo))
    if len(f) != len(v):
        raise G.ErroGeo5(f"O grupo {titulo} do GEO5 tem {len(f)} campos e o app esperava {len(v)}")
    for a, b in zip(f, v):
        t.digitar(a, b)


def _curva(t, w, g, pts):
    """Eoed type = variable: o botão ... abre a tabela; o ponto (0; 0) já vem nela."""
    t.escolher(_listas(t, g)[0], 1)
    campo = max(t.visiveis("TEnvTextInputControl", t.grupo(w, g.window_text())), key=lambda q: q.rectangle().top)
    campo.parent().click(coords=(campo.rectangle().right - campo.parent().rectangle().left + 10, 12))
    q = t.janela("TG5SoilDlgGraphEdit")
    min((b for b in t.visiveis("TEnvButton", q) if not b.window_text()), key=lambda b: b.rectangle().top).click()
    n = t.janela("TG5SoilDlgGraph")
    for ponto in pts:
        if ponto[0] == 0:
            continue
        for a, b in zip(t.campos(n), ponto):
            t.digitar(a, b)
        t.botao("Add", n).click()
        time.sleep(0.7)
        t.erro()
    t.botao("Cancel", n).click()
    time.sleep(0.6)
    t.botao("OK", q).click()
    time.sleep(0.7)


def preencher_solo(t, w, c, s, camada):
    """Campos do recalque no quadro Edit soil parameters. O aterro não recalca no GEO5, mas os campos dele não podem ficar
    vazios: vão os da primeira camada, que não entram na conta."""
    metodo, p = c["metodo"], s if camada else c["camadas"][0]
    if metodo == "eoed":                                     # ν é obrigatório no GEO5; com Eoed dado ele não entra no recalque
        g = t.grupo(w, "Settlement - oedometric modulus")
        t.digitar(t.campos(g)[0], p.get("nu", POISSON))
        if "curva" in p:
            if c["adensamento"]:
                raise G.ErroGeo5("O GEO5 não aceita a curva oedométrica junto com a análise de adensamento")
            _curva(t, w, g, p["curva"])
        else:                                                # Eoed pode já ter vindo do Slope Stability
            f = t.campos(g)[-1]
            lido = t.lido(f)
            if not isinstance(lido, float) or abs(lido - p["Eoed"] / 1000) > 1e-4 * p["Eoed"]:
                t.digitar(f, p["Eoed"] / 1000)
    elif metodo == "C":
        _valores(t, w, "Settlement - compression constant", [p["C"]])
    elif metodo == "Cc":
        _valores(t, w, "Settlement - compression index", [p["Cc"], p["e0"]])
    elif metodo == "soft":
        _valores(t, w, "Settlement- soft soil", [p["lam"]])
    elif metodo == "dmt":
        _valores(t, w, "Settlement - constrained modulus", [p["M"] / 1000])
    elif metodo == "nen":
        titulo, sec = "Settlement - NEN (Buismann, Ladd)", c["secundario"]
        t.escolher(_listas(t, t.grupo(w, titulo))[0], 1 if sec else 0)
        _valores(t, w, titulo, [p["Cc"], p["e0"], p["Cr"] if "sigma_p" in p else p["Cc"], _sigma_p(p)] + ([p["Car"] or CA_ZERO, p["Ca"] or CA_ZERO, p["tp"], p["ts"]] if sec else []))
    else:
        titulo = "settlement - Janbu"
        t.escolher(_listas(t, t.grupo(w, titulo))[0], JANBU.index(p["janbu"]))
        v = [p["m_j"]]
        if p["janbu"] == "cohesionless":
            v.append(p["j"])
        elif p["janbu"].startswith("oc_"):
            v += [_sigma_p(p), p["mr"] if "sigma_p" in p else p["m_j"]]
        _valores(t, w, titulo, v)
    z = t.grupo(w, "Settlement - influence zone computation")
    if z is not None:
        t.digitar(t.campos(z)[0], s["m"] if camada else 0.1)        # o aterro não recalca: m dele só preenche o campo
    k = t.grupo(w, "Consolidation")
    if k is not None:
        dentro = camada and c["adensamento"]["topo"] <= c["camadas"].index(s) < c["adensamento"]["base"]
        modo = 0 if not dentro else 1 if "k" in s else 2
        t.escolher(_listas(t, k)[0], modo)
        if modo:
            t.digitar(t.campos(t.grupo(w, "Consolidation"))[0], s["k"] if modo == 1 else s["cv"])
        if t.grupo(w, "Consolidation - settlement") is not None:     # com k, o GEO5 tira cv = k·Eoed/γw deste módulo
            _valores(t, w, "Consolidation - settlement", [POISSON, s["cv"] * GAMA_W / s["k"] / 1000 if modo == 1 else 10.0])


def sobrecarga(t, q):
    """Janela New surcharges: tipos na ordem strip, trapezoid, concentrated, line."""
    t.quadro("Surcharge")
    t.clicar("Add textually")
    w = t.janela("TGeo2DDlgSurcharge")
    listas = lambda: sorted(t.visiveis("TEnvDropDown", w), key=lambda x: x.rectangle().top)          # noqa: E731
    t.escolher(listas()[0], ["strip", "trapezoidal", "concentrated", "line"].index(q["tipo"]))
    t.escolher(listas()[1], 0 if q["z"] is None else 1)
    prop = t.grupo(w, "Surcharge properties")
    v = ([q["z"]] if q["z"] is not None else []) + [q["x"]] + ([q["l"]] if "l" in q else []) + ([q["b"], q["y"]] if "b" in q else [])
    f = t.campos(prop)
    if len(f) != len(v):
        raise G.ErroGeo5(f"Sobrecarga {q['nome']}: o quadro do GEO5 tem {len(f)} campos e o app esperava {len(v)}")
    for a, b in zip(f, v):
        t.digitar(a, b)
    for a, b in zip(t.campos(t.grupo(w, "Surcharge magnitude")), [q["q"]] + ([q["q2"]] if "q2" in q else [])):
        t.digitar(a, b)
    t.digitar(t.campos(w)[0], q["nome"])
    concluir(t, w)


def drenos(t, q):
    t.quadro("Vertical drains")
    t.clicar("Add textually")
    w = t.janela("TGeo2DDlgVerticalDrain")
    listas = lambda: sorted(t.visiveis("TEnvDropDown", w), key=lambda x: x.rectangle().top)          # noqa: E731
    t.escolher(listas()[0], 0 if q["z"] is None else 1)
    t.escolher(listas()[1], ["triangular", "quadrada"].index(q["malha"]))
    t.escolher(listas()[2], ["areia", "geodreno"].index(q["tipo"]))
    v = [q["lp"]] + ([q["z"]] if q["z"] is not None else []) + [q["x"], q["l"], q["b"]]
    f = t.campos(t.grupo(w, "Area parameters"))
    if len(f) != len(v):
        raise G.ErroGeo5(f"Drenos {q['nome']}: o quadro do GEO5 tem {len(f)} campos e o app esperava {len(v)}")
    for a, b in zip(f, v):
        t.digitar(a, b)
    for a, b in zip(t.campos(t.grupo(w, "Drain parameters")), [q["d"]] if q["tipo"] == "areia" else [q["bp"], q["tp"] * 1000]):
        t.digitar(a, b)
    t.digitar(t.campos(w)[0], q["nome"])
    concluir(t, w)


def concluir(t, w):
    """Add e Cancel: a janela fica aberta para o próximo item."""
    t.botao("Add", w).click()
    time.sleep(0.9)
    t.erro()
    t.botao("Cancel", w).click()
    time.sleep(0.8)


def agua(t, pts):
    p = t.quadro("Water")
    b = t.botao("Replace GWT", p) or t.botao("Input GWT", p)
    if b is not None:
        b.click()
    else:
        t.visiveis("TEnvToolScroller", p)[-1].click(coords=(60, 10))
    time.sleep(0.6)
    t.pontos(pts)


def camada_que_adensa(t, c):
    """Analysis da etapa 1: Top interface, Bottom interface (a interface 1 é o terreno) e Water outflow."""
    a = c["adensamento"]
    t.quadro("Analysis")
    ls = lambda: sorted([x for x in t.visiveis("TEnvDropDown") if x.rectangle().top > 450], key=lambda x: x.rectangle().top)          # noqa: E731
    for i, k in enumerate((a["topo"], a["base"], ["cima", "baixo", "ambos"].index(a["drenagem"]))):
        t.escolher(ls()[i], k)


def tempo(t, et):
    p = t.painel()
    if p is None or p.window_text() != "Analysis":
        t.quadro("Analysis")
    t.nome = "Analysis"
    if et["final"]:
        t.clicar("Overall settlement", classe="TEnvCheckBox")
        return
    lista = next(x for x in t.visiveis("TEnvDropDown") if x.rectangle().top > 450)
    t.escolher(lista, 1 if et["carga"] == "linear" else 0)
    f = next(x for x in sorted(t.visiveis("TEnvTextInputControl"), key=lambda x: x.rectangle().top) if x.rectangle().top > 450)
    t.digitar(f, et["duracao"])


def analisar(t, dest):
    t.quadro("Analysis")
    q = t.espera(lambda: t.visiveis("TSettlementFrameAnalysis"), "o quadro Analysis")[0]
    q.click(coords=(28, 30))                            # botão Analyze: é desenhado, não é um botão do Windows
    time.sleep(2)
    t.g._esperar_pronto()
    m = t.g._visivel("TMsgBox")
    if m is not None:
        foto(m.handle, dest / "erro_analise.png")
        t.g._responder(m, ("OK",))
        raise G.ErroGeo5(f"O GEO5 não calculou a etapa {t.n}; a mensagem dele está em {dest / 'erro_analise.png'}")


# ------------------------------------------------------------------ relatório
def _f(s):
    return float(s.replace(" ", "").replace(".", "").replace(",", "."))


def ler_relatorio(txt):
    """{etapa: {s (mm), zona (m)}} e a tabela de adensamento [(dias, primário, secundário, total)] do relatório em texto."""
    etapas, tabela = {}, []
    partes = re.split(r"Results \(Construction stage (\d+)\)", txt)
    for n, corpo in zip(partes[1::2], partes[2::2]):
        s = re.search(r"Maximum settlement\s*=\s*([-\d.,]+)\s*mm", corpo)
        z = re.search(r"Maximum depth of influence zone\s*=\s*([-\d.,]+)\s*m", corpo)
        if s:
            etapas[int(n)] = {"s": _f(s.group(1)), "zona": _f(z.group(1)) if z else None}
        if "Consolidation table" in corpo:
            for li in corpo.split("Consolidation table")[1].splitlines():
                p = li.split("\t")
                if len(p) >= 4 and re.fullmatch(r"[\d.,]+", p[0].strip() or "-"):
                    tabela.append([_f(q) if q.strip() else None for q in p[:4]])
    return etapas, tabela


# ------------------------------------------------------------------ rodada completa
def rodar(c, pasta, pasta_exe=None, log=print):
    dest = Path(pasta)
    dest.mkdir(parents=True, exist_ok=True)
    if any(et["na"] and not c["na"] for et in c["etapas"]):
        raise G.ErroGeo5("O preenchimento do GEO5 precisa do nível d'água já na etapa 1 quando uma etapa seguinte tem água")
    if any("curva" in q for q in c["camadas"]) and c["adensamento"]:
        raise G.ErroGeo5("O GEO5 não aceita a curva oedométrica junto com a análise de adensamento")
    for q in c["camadas"]:                                       # recusa antes de abrir o GEO5
        if "OCR" in q:
            _sigma_p(q)
    xml = dest / "perfil.xml"
    perfil_xml.gerar({**c, "etapas": c["etapas"][:1]}, xml)
    kw = {"pasta": pasta_exe} if pasta_exe else {}
    adensar, g, s = bool(c["adensamento"]), None, None
    with trava.usar(log=log):
        try:
            log("GEO5: Slope Stability, importar o perfil e copiar")
            g = G.Geo5("slope_stability", log=log, **kw)
            g.abrir()
            g.importar_xml(xml)
            g.copiar_dados()
            log("GEO5: Settlement, colar o perfil")
            s = G.Geo5("settlement", log=log, **kw)
            s.abrir()
            s.colar_dados_novo()
            g.fechar()
            g = None
            t = Tela(s, False)
            t.dest = dest
            if adensar:
                adensamento(t)
                t.adensar = True
            log("GEO5: solos")
            solos(t, c)
            if c["incompressivel"]:
                base_incompressivel(t, c)
            if adensar:
                camada_que_adensa(t, c)
            na = c["na"]
            for et in c["etapas"][1:]:
                log(f"GEO5: etapa {et['n']}")
                t.nova_etapa()
                if adensar:                      # a etapa nova abre no Analysis, que não deixa sair com a duração vazia
                    tempo(t, et)
                for a in et["aterros"]:
                    aterro(t, a, len(c["camadas"]))
                for q in et["sobrecargas"]:
                    sobrecarga(t, q)
                for q in et["drenos"]:
                    drenos(t, q)
                if et["na"] != na:
                    agua(t, et["na"])
                    na = et["na"]
            log("GEO5: análise")
            fotos = []
            for et in c["etapas"][-1:] if adensar else c["etapas"][1:]:
                if t.n != et["n"]:
                    t.etapa(et["n"])
                analisar(t, dest)
            foto(s.main.handle, dest / "settlement.png")
            fotos.append(("Resultado no GEO5 Settlement, última etapa", str(dest / "settlement.png")))
            rel = s.exportar_relatorio(dest / "relatorio.txt")
            s.salvar_como(dest / "recalque.gpo")
        except Exception:
            for q in (s, g):
                if q is not None and q.main is not None:
                    try:
                        foto(q.main.handle, dest / "erro_tela.png")
                        break
                    except Exception:  # noqa: BLE001
                        pass
            raise
        finally:
            for q in (s, g):
                if q is not None:
                    try:
                        q.fechar()
                    except Exception as e:  # noqa: BLE001
                        log(f"  (não consegui fechar o GEO5: {e})")
    etapas, tabela = ler_relatorio(Path(rel).read_text(encoding="utf-8-sig", errors="replace"))
    if not etapas:
        raise G.ErroGeo5(f"O relatório do GEO5 não trouxe o recalque; veja {rel}")
    return {"etapas": etapas, "tabela": tabela, "fotos": fotos, "relatorio": str(rel)}
