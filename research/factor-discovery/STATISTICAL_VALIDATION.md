# Validação estatística

## O que foi feito (ao nível dos fatores)

- **Métrica:** IC de Spearman a 6 meses, 162 coortes mensais sobrepostas.
- **Dependência temporal:** erro de Hansen-Hodrick com 5 desfasamentos e distribuição t com 26 graus de
  liberdade, o que equivale a cerca de 27 observações independentes.
- **Correlação entre empresas:** cada mês conta como uma observação (o IC), não cada empresa.
- **Intervalos:** bootstrap estacionário, bloco médio de 12 meses, 10 000 réplicas.
- **Testes múltiplos:** Benjamini-Hochberg e Holm sobre os 14 fatores primários.
- **Observações sem sobreposição:** verificação à parte; no A2 o t desce de 1,72 para 1,12.
- **Pré-registo:** protocolo e hashes congelados antes de qualquer retorno; uma única execução.

## Resultado

O menor p é 0,049 (A2). Depois da correção, o menor q é 0,66. Nenhum fator é significativo.

## Potência e calibração

- Para passar a correção sobre 14 testes, o melhor fator precisava de um IC na ordem de **0,05 a 0,07**, dado o
  erro-padrão observado (cerca de 0,02 a 0,03). O estudo só conseguiria detetar efeitos grandes.
- O estimador usado ainda rejeita cerca de 6% das vezes num teste de 5% sob ausência de efeito (o previsto de
  início, Newey-West com 6 desfasamentos, rejeitava cerca de 9%). Isto favoreceria o fator, e mesmo assim
  nenhum passou.

## O que não foi feito

Reality Check de White, SPA de Hansen, Sharpe deflacionado, PBO, walk-forward e validação cruzada de pesos
aplicam-se a carteiras ou à escolha entre configurações. Não houve carteiras. Para as estratégias anteriores,
estes testes estão em [research/independent-audit/INFERENCE.md](../independent-audit/INFERENCE.md).

**Natureza da evidência:** 2013-2026 é investigação exploratória sobre um período já visto; 1996-2012 é
validação histórica complementar; não existe validação prospetiva.
