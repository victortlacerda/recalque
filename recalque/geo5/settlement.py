"""GEO5 Settlement: leva o caso, calcula e lê o relatório.

1. Slope Stability: File > Import (perfil_xml.py) e Edit > Copy data: interfaces, solos básicos, água e configuração;
2. Settlement: Edit > Paste data into new project. Só a etapa 1 vai na colagem;
3. na tela: adensamento, solos, base incompressível, etapas, aterros, sobrecargas, água e tempos;
4. Analysis de cada etapa e File > Print document em texto."""
from __future__ import annotations

import time

from pywinauto.controls.hwndwrapper import InvalidWindowHandle

from . import driver as G

ETAPA1 = ["Project", "Settings", "Interfaces", "Incompressible subsoil", "Soils", "Assign", "Surcharge", "Vertical drains", "Water", "Stage settings", "Analysis"]
ETAPA2 = ["Embankment", "Earth cut", "Assign", "Surcharge", "Vertical drains", "Water", "Analysis"]
POISSON = 0.30         # o GEO5 exige ν no quadro do solo mesmo com Eoed informado; nesse modo ele não entra no recalque


def _n(v):
    return f"{v:.10g}".replace(".", ",") if abs(v) >= 1e-4 or v == 0 else f"{v:.12f}".rstrip("0").replace(".", ",")


class Tela:
    def __init__(self, g, adensar):
        self.g, self.adensar = g, adensar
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
            foto = ""
            try:
                from .foto import foto as tirar
                self.g.erro_foto = tirar(m.handle)
                foto = " (foto da mensagem guardada)"
            except Exception:  # noqa: BLE001
                pass
            self.g._responder(m, ("OK",))
            raise G.ErroGeo5(f"O GEO5 recusou um valor no quadro {self.nome}{foto}")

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
