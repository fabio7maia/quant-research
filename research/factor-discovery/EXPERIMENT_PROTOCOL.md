# Protocolo experimental fd-v1 (congelado)

Congelado em 2026-12-11, antes de calcular qualquer retorno futuro, IC ou ranking.

- Ficheiro: [protocol-fd-v1.json](../../results/factor-discovery/frozen/protocol-fd-v1.json)
- sha256: `ccbf590006dc5758d1f5cf66f3a08a10f9db49581626ec0c78ff05888033e1e7`
- O código recusa correr sobre dados reais se o protocolo, o código ou os dados não coincidirem com os
  hashes registados. Correções posteriores aos resultados são "post hoc" e não promovem nada.

## O que se testa

- **14 fatores primários:** momentum (A1 12-1, A2 6-1, A3 residual), crescimento (B1 CFO, B2 receitas,
  B3 ativos), qualidade (C1 lucro bruto/ativos, C2 lucro operacional/ativos, C3 acréscimos), valor
  (D1 EBIT/EV, D2 FCF/capitalização, D3 capital próprio/capitalização), E1 surpresa de resultados e
  F1 baixa volatilidade.
- **6 secundários** (nunca promovíveis) e blends CFO/momentum (só descritivos).
- **Universo principal:** membros do S&P 500 em cada data, não financeiros, com os 13 fatores presentes (275
  empresas em média). O C1 é avaliado, e pode ser promovido, no seu próprio universo.
- **Período:** sinais mensais desde 2012-12 (já estudado, não é um período novo). Preços de 1996 a 2012 como
  complemento, só para fatores de preço.
- **Métrica principal:** IC de Spearman a 6 meses. Horizontes de 3, 12, 24 e 36 meses como verificação.
- **Estatística:** t com erro de Hansen-Hodrick e distribuição t de Student; correção de Benjamini-Hochberg e
  Holm sobre os 14 fatores.

## Um fator passa se cumprir tudo

1. IC no sentido previsto (o B2 é bilateral).
2. q de Benjamini-Hochberg até 0,10.
3. IC médio a 6 meses de pelo menos 0,02.
4. Mesmo sinal a 3 e a 12 meses.
5. Mesmo sinal em pelo menos 2 de 3 subperíodos.
6. Melhor quintil pelo menos 1 ponto por ano acima do universo.
7. Mesmo sinal nas empresas nunca usadas na investigação anterior.
8. Nos fatores de preço, mesmo sinal em 1996-2012.
9. Nos fatores já vistos antes, melhor quintil também acima do universo nessas empresas.

## Decisão

| Decisão | Critério |
|---|---|
| **GO** | Pelo menos um fator passa e continua a passar nas 12 sensibilidades de dados |
| **HOLD** | Nenhum GO, mas indícios em pelo menos 2 famílias (ou um fator que passa e não resiste) |
| **STOP** | Tudo o resto |

"Indício": IC a 6 meses de pelo menos 0,02 com p até 0,05 sem correção, quintil de topo pelo menos 1 ponto por
ano acima, 2 de 3 subperíodos, empresas não usadas antes e, nos fatores de preço, 1996-2012.

## Alterações feitas antes do congelamento

| Alteração | Razão |
|---|---|
| Fator retirado do universo comum pode ser promovido no seu universo | Sem isto o C1 não seria realmente testado |
| p com distribuição t de Student | Poucas observações independentes |
| Erro de Hansen-Hodrick em vez de Newey-West com 6 desfasamentos | O anterior dava cerca de 9% de falsos positivos num teste de 5%; o novo cerca de 6% |
| Receitas com prioridade a `Revenues` e mesmo conceito nos dois anos | Mistura de conceitos dava quedas falsas de 99% |

## Limitações conhecidas à partida

- Potência baixa: com este historial, um IC verdadeiro de 0,02 a 0,04 pode não ser detetado.
- O teste ainda rejeita um pouco mais do que o nível nominal (cerca de 6% em vez de 5%).
- BRK-B, V e, em muitas datas, GOOG/GOOGL ficam fora do universo comum por falta de número de ações.
- As sensibilidades de SIVB/SBNY, FRC e setor atual quase não podem mudar a decisão: essas observações não
  entram no universo principal. FRC e SBNY ficam também fora das células de preço com financeiras, por
  identidade não verificada.
