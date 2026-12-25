"""GEO5 XML do caso, no formato do Slope Stability, para levar ao Settlement.

O Settlement não importa XML. O caminho é: o Slope Stability importa este arquivo, copia os dados (Edit > Copy data) e o
Settlement cola num projeto novo. Vão por aqui as interfaces, os solos, as etapas, os aterros, as sobrecargas em faixa e a água."""
from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

from ..calculo import colunas, z_em
from . import config_xml

MODELO = Path(__file__).resolve().parent / "modelos" / "sheeting_check_brasil.xml"
GWT, SEM_AGUA = "{033E4FCA-3140-443B-ADD2-0F4DDD09F5AD}", "{5B52DC08-C2BD-4DDD-A545-9EFF126CA900}"
FAIXA, NO_TERRENO, PERMANENTE = "{1B2B29A3-B224-4C8C-83F8-2110E582AA5C}", "{CCBB035F-8952-4D72-BA2C-43EC89F95A0E}", "{1665094A-0ECE-47A1-9144-187F43C7EA3A}"
RECALQUE_EOED = "{CC5AB7A5-DDAE-4431-8A62-A67879398EBC}"
# Resistência não entra no recalque, mas o Slope Stability só importa o solo com φ e c. O Settlement não usa estes dois.
PHI, COESAO = 30.0, 1.0


def pt(v):
    return f"{v:.2f}".replace(".", ",")


def num(v, un):
    return f"{pt(v)}[{un}]"


def numE(v, un):
    return f"{v:.3E}".replace(".", ",") + f"[{un}]"


def guid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def _sub(pai, tag, **at):
    return ET.SubElement(pai, tag, at)


def _linha(pai, tag, pts, **at):
    e = _sub(pai, tag, **at)
    for x, z in pts:
        _sub(e, "Point", X=pt(x), Z=pt(z))
    return e


def _solo(pai, s, eoed_mpa):
    e = _sub(pai, "Soil", GUID=guid())
    pr = _sub(e, "Params")
    for gid, com, at in (
            ("{33027492-63DC-4DF8-B6F6-32E8684791DF}", "Name", {"String": s["nome"]}),
            ("{A50F5DE8-A901-4678-85BB-65CAEC97423A}", "Unit weight", {"Float": numE(s["gamma"], "Force_kN/Length_m^3")}),
            ("{65CFB646-4ACA-4478-9079-16C62D80BA77}", "Stress-state", {"Enum": "{0150E96F-9FBE-4A79-9469-F693407858B5}", "EnumComment": "effective"}),
            ("{58881A7D-CEF1-4940-8D71-23F6239C880F}", "Shear strength", {"Enum": "{AF9E3246-3A40-4E30-BD4B-6C0425902E8A}", "EnumComment": "Mohr-Coulomb"}),
            ("{78DEC8FD-F834-49DD-9691-6E142E273EBC}", "Angle of internal friction", {"Float": numE(PHI, "Angle_deg")}),
            ("{43BE2714-22C7-41CE-BA21-41F8BCD5915E}", "Cohesion of soil", {"Float": numE(COESAO, "Stress_kPa")}),
            ("{E02BC29B-02A9-4435-A76F-FEC32416B9E1}", "Settlement analysis", {"Enum": RECALQUE_EOED, "EnumComment": "input E\\_oed\\-"}),
            ("{9EFDD245-438C-4E78-9F2C-096096EE0B68}", "Oedometric modulus", {"Float": numE(eoed_mpa, "Stress_MPa")}),
            ("{FCAA274C-9663-4712-AC65-6A7DFBAEDB82}", "Calc. mode of uplift", {"Enum": "{ECE6A155-33E8-4B78-B96A-61F49C48EAD3}", "EnumComment": "standard"}),
            ("{06F4DC89-878F-4044-BED5-0587E7881493}", "Saturated unit weight", {"Float": numE(s["gamma_sat"], "Force_kN/Length_m^3")}),
            ("{D2B4CFB2-D274-45C2-B6C3-141109FD95E6}", "Soil foliation", {"Enum": "{F77428FF-A504-443D-83FE-BD893E8EE276}", "EnumComment": "not considered"})):
        _sub(pr, "Param", GUID=gid, Comment=com, **at)
    pa = _sub(e, "Pattern")
    for k, v in (("Hatch", "GEO_SILT"), ("Color", "$00808080"), ("Background", "clDefault"), ("Saturation", "50")):
        _sub(pa, k, Value=v)
    return e.get("GUID")


def _maior_vao(f, xs):
    """x onde a altura f(x) é maior, para o ponto de atribuição cair com folga dentro da região."""
    xs = sorted(set(xs) | {(a + b) / 2 for a, b in zip(xs, xs[1:])})
    x = max(xs, key=f)
    return x, f(x)


def atribuicoes(c, ate):
    """(x, z, solo) de cada região até a etapa `ate`: solo é ("c", i) ou ("a", i)."""
    x0, x1 = c["x_min"], c["x_max"]
    xs = sorted({x0 + (x1 - x0) * (i + .5) / 40 for i in range(40)})
    out = []
    for i in range(len(c["camadas"])):
        esp = lambda x: min(colunas(c, x)[i][0] - colunas(c, x)[i][1], 4.0)       # noqa: E731
        x, h = _maior_vao(esp, xs)
        if h > 0.02:
            out.append((x, colunas(c, x)[i][0] - h / 2, ("c", i)))
    for et in c["etapas"][:ate]:
        for a in et["aterros"]:
            p = a["pontos"]
            alt = lambda x: z_em(p, x) - z_em(a["sob"], x)                       # noqa: E731
            x, h = _maior_vao(alt, sorted({q[0] for q in p}))
            out.append((x, z_em(a["sob"], x) + h / 2, ("a", a["solo"])))
    return out


def gerar(c, destino):
    mod = ET.parse(MODELO).getroot()
    raiz = ET.Element("Geo5")
    raiz.append(mod.find("ProjectData"))
    cp = mod.find("CalculationParameters")
    cp.text = config_xml.ajustar(cp.text, c["metodo"], c["zona"], c["percentual"])
    raiz.append(cp)
    solos = _sub(raiz, "Soils")
    ids = {}
    for i, s in enumerate(c["camadas"]):
        ids["c", i] = _solo(solos, s, s.get("Eoed", 10000.0) / 1000)       # nos outros métodos a tela do Settlement troca o parâmetro
    for i, s in enumerate(c["solos_aterro"]):
        ids["a", i] = _solo(solos, s, 10.0)                                 # o aterro não recalca no GEO5: o módulo não entra
    linhas = [c["terreno"]] + [s["base"] for s in c["camadas"][:-1]]
    zs = [p[1] for li in linhas for p in li]
    guias = []
    for et in c["etapas"]:
        st = _sub(raiz, "Stage", Comment=f"No. {et['n']}")
        if et["n"] == 1:
            itf = _sub(st, "Interfaces", Unit="m", MinX=pt(c["x_min"]), MaxX=pt(c["x_max"]), Depth=pt(max(5.0, (max(zs) - min(zs)) * 0.5)))
            for li in linhas:
                _linha(itf, "Interface", li)
        for a in et["aterros"]:
            _linha(_sub(st, "Embankment", Unit="m"), "Interface", a["pontos"])
        at = _sub(st, "Assignments")
        for x, z, k in atribuicoes(c, et["n"]):
            _sub(at, "Assignment", X=num(x, "Length_m"), Z=num(z, "Length_m"), Soil=ids[k])
        sb = _sub(st, "Surcharges")
        for g in guias:
            _sub(sb, "Surcharge", GUID=g)
        for q in et["sobrecargas"]:
            if q["tipo"] == "strip" and q["z"] is None:
                s = _sub(sb, "Surcharge", GUID=guid())
                guias.append(s.get("GUID"))
                _sub(s, "Name", Value=q["nome"])
                pr = _sub(s, "Properties", Type=FAIXA, Comment="strip", Origin=num(q["x"], "Length_m"), Length=num(q["l"], "Length_m"), Slope=num(0, "Angle_deg"))
                _sub(pr, "Location", Type=NO_TERRENO, Comment="on terrain")
                _sub(pr, "ActionType", Type=PERMANENTE, Comment="permanent")
                _sub(s, "Magnitude", Value=num(q["q"], "Force_kN/Length_m^2"))
        if et["na"]:
            _linha(_sub(st, "Water", Type=GWT, Comment="GWT"), "GWT", et["na"], Unit="m")
        else:
            _sub(st, "Water", Type=SEM_AGUA, Comment="No water")
        _sub(st, "SettingsData", DesignSituation="{27A9ECAE-EF4D-4291-996E-04974E36A6C6}", Comment="permanent")
        an = _sub(_sub(st, "Analyses"), "Analysis")
        _sub(an, "SlipSurfaceType", Type="{C4BEC951-B37F-4157-8E73-6900A42D417F}", Comment="circular")
        _sub(an, "AnchorsAsInfinite", Value="false")
        _sub(an, "Method", Type="{00535E85-8315-4DE4-8D03-37C68AE0E79F}", Comment="Bishop")
        _sub(an, "AnalysisType", Type="{82EA9033-8B05-47FA-80B7-C334F73D9E25}", Comment="Standard")
        xm = (c["x_min"] + c["x_max"]) / 2             # círculo qualquer que corte o terreno: o importador exige um, o recalque não usa
        zt = z_em(et.get("superficie") or c["terreno"], xm)
        _sub(an, "SlipSurface", CenterX=num(xm, "Length_m"), CenterZ=num(zt + 4, "Length_m"), Radius=num(5, "Length_m"))
    ET.indent(raiz)
    ET.ElementTree(raiz).write(Path(destino), encoding="utf-8", xml_declaration=True)
    return Path(destino)
