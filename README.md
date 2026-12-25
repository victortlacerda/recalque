# Recalque do terreno (GEO5 Settlement)

Calcula o recalque causado por aterros, sobrecargas e rebaixamento da água, confere no GEO5 2024 e gera a memória de cálculo.

## Usar

Abra `PROGRAMA_GEO5.bat`. A interface abre no navegador e o cálculo manual acompanha cada mudança. As medidas em verde podem ser digitadas direto no desenho.

```powershell
python programa_geo5.py --caso exemplos\aterro_argila_mole.json
```

Com `--sem-geo5` sai só o cálculo manual e a memória. Os resultados ficam em `resultados\`.

## O que calcula

- Métodos do GEO5: módulo oedométrico (Eoed, Edef ou curva), constante C, índice Cc, NEN, solo mole (λ), Janbu e DMT.
- Zona de influência por percentual de σor ou por resistência estrutural.
- Etapas de construção, aterros por medidas ou por pontos, sobrecargas em faixa, trapezoidais, concentradas (força numa área l × b) e em linha.
- Adensamento no tempo com carga instantânea ou crescente.
- Drenos verticais por etapa: geodreno ou dreno de areia, malha triangular ou quadrada.
- Adensamento secundário. O GEO5 só o calcula no método NEN; nos outros métodos ele é só do cálculo manual, aparece separado e não entra na comparação.
- Limites do projeto: recalque, distorção e recalque depois da obra.

Valor que falta vira mensagem de erro. O programa não adota número no lugar.

## Fora do alcance

Recalque próprio do aterro e escavação (Earth cut).

A ruptura do aterro na condição não drenada também não sai daqui. Abaixo do resultado o app mostra os dados e um botão que abre o [app de estabilidade de taludes](https://github.com/victortlacerda/estabilidade-taludes) já preenchido com a geometria, as camadas, os pesos e o nível d'água do aterro. As duas pastas precisam estar lado a lado. Falta só preencher a resistência: na argila mole, Su no campo c' (o φ' já vai 0); nas outras camadas, c' e φ'. Se o caso tem sobrecarga, ela também é digitada lá.

## Testes

```powershell
python testes\test_calculo.py
```

Preparação: Python 3.12 e `pip install -r requirements.txt`.
