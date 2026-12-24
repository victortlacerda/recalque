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
- Etapas de construção, aterros por medidas ou por pontos, sobrecargas em faixa, trapezoidais, retangulares e concentradas.
- Adensamento no tempo com carga instantânea ou crescente.
- Limites do projeto: recalque, distorção e recalque depois da obra.

Valor que falta vira mensagem de erro. O programa não adota número no lugar.

## Fora do alcance

Drenos verticais, recalque próprio do aterro e escavação (Earth cut).

## Testes

```powershell
python testes\test_calculo.py
```

Preparação: Python 3.12 e `pip install -r requirements.txt`.
