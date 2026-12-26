"""Capítulo opcional da memória com a comparação feita pelo otimizador."""
from __future__ import annotations

from pathlib import Path

from .croquis import CORES, _salvar, br, plt
from .otimizador import CAMPOS, NOMES


def figura(o, arq):
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    for (k, v), cor in zip(o["curvas"].items(), CORES):
        q = o["escolhas"][k]
        ax.plot(v["t"], v["r"], color=cor, lw=1.8, label=f"{NOMES[k]}: {br(q['residual'], 1)} mm em {br(o['prazo'], 0)} dias")
        ax.plot(o["prazo"], q["residual"], "o", color=cor, ms=5)
    ax.axhline(o["limite"], color="#555", ls="--", lw=1, label=f"residual aceito, {br(o['limite'], 1)} mm")
    ax.axvline(o["prazo"], color="#555", ls=":", lw=1, label=f"prazo, {br(o['prazo'], 0)} dias")
    ax.set_ylim(bottom=0)
    ax.set_xlabel("dia da retirada da sobrecarga ou da entrega (dias)")
    ax.set_ylabel("recalque residual (mm)")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=9, frameon=False)
    return _salvar(fig, arq)


def capitulo(d, c, o, pasta):
    d.h(1, "Otimizador: drenos e sobrecarga temporária")
    fx = "; ".join(f"{CAMPOS[k]} de {br(v[0])} a {br(v[-1])} m" if len(v) > 1 else f"{CAMPOS[k]} de {br(v[0])} m" for k, v in o["faixas"].items())
    d.p(f"Critério: em {br(o['prazo'], 0)} dias, contados do início da primeira carga, o recalque que ainda falta tem de ser no máximo {br(o['limite'], 1)} mm. "
        f"Faixas estudadas: {fx}. Das {o['combinacoes']} combinações, {o['passam']} atendem.")
    d.p("A sobrecarga temporária é um aterro a mais sobre a crista, com os mesmos taludes e o mesmo solo, posto com o último aterro e retirado no prazo. O recalque residual, em cada furo, é:")
    d.eq(r"s_{res}=s_{total}-\min\left(s_{p};\,U\,s_{p,s}\right)-s_{sec}(t)" if not o["desconta"] else r"s_{res}=s_{total}-U\,s_{p,s}-s_{sec}(t)")
    d.p("em que s_total é o recalque final só com a carga permanente, s_p é a parte primária dele, s_p,s é o primário com a sobrecarga, U é o grau médio de adensamento no prazo e s_sec(t) é o secundário já ocorrido. "
        + ("O recalque que passa do primário permanente desconta do secundário, por escolha do usuário." if o["desconta"] else "O ganho da sobrecarga para no primário permanente: o secundário não é reduzido, a favor da segurança.")
        + " A subida do terreno na retirada da sobrecarga não é calculada.")
    if not o["escolhas"]:
        q = o["mais_perto"]
        d.p(f"**Nenhuma combinação atende.** A que chega mais perto deixa {br(q['residual'], 1)} mm.")
        return
    esc = o["escolhas"]
    lin = []
    def linha(nome, f):
        lin.append([nome] + [f(q) for q in esc.values()])
    if o["drenos"]:
        linha("Espaçamento b (m)", lambda q: br(q["b"]))
        linha("Comprimento lp (m)", lambda q: br(q["lp"]))
    linha("Sobrecarga temporária (m)", lambda q: br(q["hs"]))
    if o["altura"]:
        linha("Altura total na fase de carga (m)", lambda q: br(q["altura"]))
    linha("Dreno (m por metro de aterro)", lambda q: br(q["dreno_m"], 1))
    linha("Sobrecarga (m³ por metro de aterro)", lambda q: br(q["sobrecarga_m3"], 1))
    if next(iter(esc.values()))["custo"] is not None:
        linha("Custo (R$ por metro de aterro)", lambda q: br(q["custo"], 0))
    linha("Recalque residual (mm)", lambda q: br(q["residual"], 1))
    linha("Folga no residual (%)", lambda q: br(q["folga_residual"] * 100, 1))
    linha("Dias para atender", lambda q: br(q["dias"], 0))
    linha("Folga no prazo (%)", lambda q: br(q["folga_prazo"] * 100, 1))
    d.tab(["Medida"] + [NOMES[k].capitalize() for k in esc], lin, "A folga é 1 menos o calculado sobre o limite.", "Opções que atendem")
    d.img(figura(o, Path(pasta) / "fig_otimizador.png"), "Recalque residual conforme o dia da retirada")
    d.p("Critérios da escolha: mais econômica, a de menor custo com os preços informados; mais conservadora, a de maior folga; equilibrada, a mais perto do ponto que juntaria o menor custo e a maior folga; "
        "menor sobrecarga, a de menor altura entre as que atendem. Nenhuma é a melhor por definição: a decisão é do projetista.")
    if any(q["hs"] > 0 for q in esc.values()):
        d.p(f"**A sobrecarga aumenta o risco de ruptura não drenada.** A altura na fase de carga passa de {br(o['altura'])} m para até {br(max(q['altura'] for q in esc.values()))} m, com a argila ainda sem ganho de resistência. A estabilidade tem de ser verificada com essa altura antes de adotar a opção.")
    d.p("Os demais capítulos desta memória são do caso como foi digitado, sem a sobrecarga temporária. O otimizador usa só o cálculo manual.")
