# Resultados negativos e o que não foi testado

## O que falhou (testado)

| Hipótese | Resultado | Porque falhou |
|---|---|---|
| Momentum 12-1 (A1) | IC 0,020 | Abaixo do mínimo de 0,02 e não significativo |
| Momentum 6-1 (A2) | IC 0,036, indício | Não resiste à correção para 14 testes (q 0,66) |
| Momentum residual (A3) | IC 0,008 | Sem efeito |
| Crescimento do CFO (B1) | IC -0,003 | Sinal contrário ao previsto |
| Crescimento das receitas (B2) | IC 0,023, com **menor** crescimento a render mais | Não significativo |
| Crescimento dos ativos (B3) | IC 0,002 | Sem efeito |
| Lucro bruto/ativos (C1) | IC 0,009 | Sem efeito |
| Lucro operacional/ativos (C2) | IC 0,014 | Sem efeito suficiente |
| Acréscimos (C3) | IC 0,003 | Sem ordenação, apesar de o melhor quintil render mais |
| EBIT/EV, FCF/capitalização, capital próprio/capitalização (D1-D3) | IC -0,014, -0,003, -0,038 | Sinal contrário ao previsto |
| Surpresa de resultados (E1) | IC 0,000 | Sem efeito, como a literatura recente sugeria para grandes empresas |
| Baixa volatilidade (F1) | IC 0,028 | Não significativo; o melhor quintil rende menos do que o universo |
| Secundários S1 a S6 | IC de -0,016 a 0,029 | Nenhum significativo, e nunca seriam promovíveis |
| Blends CFO/momentum | IC 0,004 a 0,016 | Todos piores do que o momentum sozinho |

Todas as células calculadas estão em `results/factor-discovery/factors/cells.json` e a execução está em
`results/factor-discovery/registry.json`.

## Não testado

| Item | Razão |
|---|---|
| Aceleração e consistência do crescimento, crescimento do EPS | Redundância e poder estatístico |
| ROE, estabilidade dos lucros, cobertura de juros, rentabilidade operacional em caixa | Idem |
| EV/EBITDA, valor relativo ao setor ou ao próprio histórico | Idem |
| Drawdown, risco de insolvência, iliquidez | Idem |
| Estimativas de analistas, revisões, guidance | Não há dados point-in-time gratuitos |
| Carteiras de 5 a 50 nomes, pesos, rebalanceamento, core-satellite | A decisão STOP parou antes |
| Comparação em carteira da S02 e da S06 com pesos CFO/momentum | Idem; respondido ao nível dos fatores |
| Reality Check, SPA, Sharpe deflacionado, PBO desta fase | Não há carteiras novas para testar |

**Estes itens não ficam em lista de espera.** Testá-los agora, depois de ver os resultados, seria procurar até
encontrar. Uma nova investigação exigiria uma razão nova e um protocolo novo.

## O que não se pode concluir

- **Não está demonstrado que os fatores não funcionam.** Com este historial, um fator só passaria com um IC
  verdadeiro na ordem de 0,05 a 0,07. Os efeitos descritos na literatura para grandes empresas são menores.
- Os resultados referem-se ao S&P 500, a empresas não financeiras, a 2013-2026 e a dados públicos gratuitos.
