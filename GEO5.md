# Como o programa usa o GEO5 2024 (Settlement)

O Settlement não tem programação externa nem importa XML. O caminho, conferido na tela, é este.

1. **Slope Stability**: File > Import do `perfil.xml` (só a etapa 1: interfaces, solos básicos, água e configuração) e Edit > Copy data.
2. **Settlement**: Edit > Paste data into new project. A colagem leva só a etapa 1.
3. **Settlement, na tela**: adensamento, solos, base incompressível, etapas, aterros, sobrecargas, drenos, água e tempos.
4. Analysis e File > Print document em texto, de onde saem os recalques, a zona de influência e a tabela de adensamento.

O Copy data não usa a área de transferência do Windows. Ele grava `AppData\Local\Fine\Geo5DataClipboard.2024`, e o programa confere a data desse arquivo. Sem isso, uma cópia que falha faria colar os dados de outro módulo.

## O que cada quadro pede

| Quadro do GEO5 | O que entra |
|---|---|
| Settings | Perform consolidation analysis. O método e a zona de influência já vêm na configuração do XML |
| Soils | Os parâmetros do método. ν é obrigatório no módulo oedométrico, mas com Eoed informado não muda o recalque |
| Incompressible subsoil | Pontos da base incompressível |
| Embankment, Assign | Superfície do aterro e o solo dele |
| Surcharge | Strip, trapezoid, concentrated e line, no terreno ou numa cota |
| Vertical drains | Área, comprimento lp, malha, espaçamento e medidas do dreno |
| Analysis | Na etapa 1, as interfaces da camada que adensa e a saída da água. Nas seguintes, a duração e a forma da carga, ou Overall settlement na última |

## Diferenças que aparecem na comparação

- **Pré-adensamento**: o GEO5 só recebe σp em kPa, um valor por solo. Com OCR maior que 1 o cálculo manual funciona, mas a conferência no GEO5 pede que se troque por σp. Com OCR = 1 o programa informa σp = 1 kPa, abaixo da tensão inicial, que dá o recalque do solo normalmente adensado.
- **Secundário**: o GEO5 só o calcula no método NEN. Nos outros, a parcela é só do cálculo manual e fica fora da comparação.
- **Curva oedométrica**: o GEO5 não a oferece com a análise de adensamento ligada.
- **Série do adensamento**: o GEO5 soma 6 termos, verificado na tabela dele. A comparação usa 6; a memória usa 400.
- **Adensamento por k**: cv = k·Eoed/γw, com γw = 10 kN/m³. Fora do método oedométrico o GEO5 pede esse Eoed num grupo à parte (Consolidation - settlement).

## Dois programas ao mesmo tempo

Só um programa pode mexer no GEO5 por vez. A trava é o arquivo `geo5_testes\GEO5_EM_USO.lock` na pasta do usuário. O programa espera a vez, não fecha janelas que não abriu e não apaga trava de outro.
