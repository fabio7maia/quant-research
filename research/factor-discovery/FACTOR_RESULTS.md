# Resultados por fator (fase 3)

Execução única do protocolo congelado ([EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md)), em 2026-12-11.
Agregados em [results/factor-discovery/factors/](../../results/factor-discovery/factors/). As tabelas são
geradas por `python -m validation.fd_report --write`.

## Decisão: STOP

**Nenhum dos 14 fatores passa.** Há um único indício, o momentum a 6 meses (A2), de uma só família. HOLD
exigia indícios em duas famílias, e GO exigia um fator que passasse tudo.

<!-- fd:decision -->
| Item | Valor |
|---|---|
| Decisão | STOP |
| Promovidos | nenhum |
| Promovidos que resistem às sensibilidades | nenhum |
| Fatores com indício | A2 |
| Famílias com indício | momentum |
<!-- /fd:decision -->

## O que os números dizem

- **Os rankings quase não distinguem as empresas.** O IC médio a 6 meses vai de -0,038 a 0,036. Um IC de 0
  significa ordenar ao acaso.
- **O melhor foi o A2 (momentum 6-1):** IC 0,036, melhor quintil 1,9 pontos por ano acima do universo, mesmo
  sinal nos três subperíodos, nas empresas não usadas antes e em 1996-2012. O p é 0,049 sem correção e 0,66
  depois de corrigir os 14 testes. Está no limite: em duas das 12 sensibilidades deixa de ser indício
  (p 0,053 e 0,075).
- **Sozinho, um p de 0,049 em 14 testes é o que o acaso produz.** Sem nenhum efeito real, esperam-se cerca de
  0,7 fatores abaixo de 0,05.
- **Valor foi contra a hipótese** (D1, D2, D3 com IC negativo neste período).
- **Crescimento do CFO**, a base das estratégias anteriores: IC -0,003. Não ordena as empresas.
- **Quintis acima do universo com IC perto de zero** (C3 +2,8, B2 +2,4 pontos por ano) não são evidência: não
  passam a significância e, no C3, nem sequer o sinal se mantém nas empresas não usadas antes.

## Fatores primários

<!-- fd:primary -->
| Fator | Universo | Sinal | IC 6M | IC 95% | t HAC | Estimador | p | Holm | BH | Q1 − U (pp/ano) | IC não visto | IC HIST | Promovido |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 | U_EVAL | 1 | 0,020 | [-0,029; 0,063] | 0,64 | HH | 0,2630 | 1,000 | 0,662 | 1,45 | 0,036 | 0,014 | não |
| A2 | U_EVAL | 1 | 0,036 | [-0,001; 0,068] | 1,72 | HH | 0,0486 | 0,681 | 0,662 | 1,94 | 0,047 | 0,022 | não |
| A3 | U_EVAL | 1 | 0,008 | [-0,026; 0,039] | 0,36 | HH | 0,3609 | 1,000 | 0,662 | 0,15 | 0,017 | 0,034 | não |
| B1 | U_EVAL | 1 | -0,003 | [-0,041; 0,036] | -0,14 | HH | 0,5567 | 1,000 | 0,662 | 1,05 | -0,003 | — | não |
| B2 | U_EVAL | -1 | 0,023 | [-0,018; 0,064] | 0,82 | HH | 0,4209 | 1,000 | 0,662 | 2,38 | 0,028 | — | não |
| B3 | U_EVAL | -1 | 0,002 | [-0,031; 0,037] | 0,07 | HH | 0,4717 | 1,000 | 0,662 | 0,85 | -0,001 | — | não |
| C1 | U_OWN | 1 | 0,009 | [-0,032; 0,050] | 0,32 | HH | 0,3768 | 1,000 | 0,662 | -0,60 | 0,008 | — | não |
| C2 | U_EVAL | 1 | 0,014 | [-0,021; 0,051] | 0,62 | HH | 0,2694 | 1,000 | 0,662 | 0,79 | 0,012 | — | não |
| C3 | U_EVAL | -1 | 0,003 | [-0,019; 0,025] | 0,18 | HH | 0,4279 | 1,000 | 0,662 | 2,78 | -0,010 | — | não |
| D1 | U_EVAL | 1 | -0,014 | [-0,055; 0,024] | -0,71 | HH | 0,7569 | 1,000 | 0,815 | -1,40 | -0,010 | — | não |
| D2 | U_EVAL | 1 | -0,003 | [-0,046; 0,033] | -0,17 | HH | 0,5676 | 1,000 | 0,662 | -1,03 | -0,005 | — | não |
| D3 | U_EVAL | 1 | -0,038 | [-0,084; 0,009] | -1,26 | HH | 0,8912 | 1,000 | 0,891 | -1,53 | -0,034 | — | não |
| E1 | U_EVAL | 1 | 0,000 | [-0,032; 0,031] | 0,00 | HH | 0,4986 | 1,000 | 0,662 | 0,61 | 0,005 | — | não |
| F1 | U_EVAL | 1 | 0,028 | [-0,044; 0,097] | 0,61 | HH | 0,2732 | 1,000 | 0,662 | -1,37 | 0,048 | 0,034 | não |
<!-- /fd:primary -->

## Critérios um a um

<!-- fd:gates -->
| Fator | g1_sign | g2_bh | g3_min_ic | g4_horizons | g5_subperiods | g6_q1_excess | g7_unseen | g8_hist | g9_exposed | Indício |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 | sim | não | não | sim | sim | sim | sim | sim | sim | não |
| A2 | sim | não | sim | sim | sim | sim | sim | sim | — | sim |
| A3 | sim | não | não | não | sim | não | sim | sim | — | não |
| B1 | não | não | não | não | não | sim | não | — | não | não |
| B2 | sim | não | sim | sim | sim | sim | sim | — | sim | não |
| B3 | sim | não | não | não | sim | não | não | — | — | não |
| C1 | sim | não | não | sim | sim | não | sim | — | — | não |
| C2 | sim | não | não | sim | sim | não | sim | — | sim | não |
| C3 | sim | não | não | não | sim | sim | não | — | sim | não |
| D1 | não | não | não | não | não | não | não | — | — | não |
| D2 | não | não | não | não | sim | não | não | — | — | não |
| D3 | não | não | não | não | não | não | não | — | — | não |
| E1 | sim | não | não | não | não | não | sim | — | — | não |
| F1 | sim | não | sim | sim | sim | não | sim | sim | não | não |
<!-- /fd:gates -->

## Fatores secundários (não promovíveis)

<!-- fd:secondary -->
| Fator | IC 6M | p | Holm | BH |
|---|---|---|---|---|
| S1 | 0,020 | 0,1033 | 0,595 | 0,310 |
| S2 | 0,011 | 0,3422 | 1,000 | 0,513 |
| S3 | 0,018 | 0,2418 | 0,967 | 0,484 |
| S4 | 0,029 | 0,0992 | 0,595 | 0,310 |
| S5 | -0,016 | 0,7667 | 1,000 | 0,767 |
| S6 | -0,008 | 0,5732 | 1,000 | 0,688 |
<!-- /fd:secondary -->

## CFO Growth e momentum

Responde à pergunta sobre a S02 e a S06 ao nível dos fatores. **O CFO Growth não acrescenta informação ao
momentum.** Juntar CFO ao momentum a 12 meses baixa o IC em todas as proporções, e na regressão conjunta o
coeficiente do CFO é praticamente zero (0,23 pontos, p 0,44; o do momentum é 1,10, p 0,31). Nenhuma das duas
variáveis é significativa e estes resultados são descritivos. As carteiras de isolamento não foram corridas,
porque a decisão parou a investigação antes.

<!-- fd:cfo_momentum -->
| Blend | IC 6M | IC − momentum | t HAC da diferença |
|---|---|---|---|
| K2 | 0,004 | -0,015 | -0,78 |
| K3 | 0,010 | -0,009 | -0,68 |
| K4 | 0,016 | -0,004 | -0,52 |

| Fama-MacBeth | Declive (pp) | t HAC | p |
|---|---|---|---|
| A1 | 1,10 | 0,49 | 0,6263 |
| B1 | 0,23 | 0,16 | 0,8775 |
<!-- /fd:cfo_momentum -->

## Sensibilidades aos dados

A decisão não muda em nenhuma das 12 sensibilidades obrigatórias.

<!-- fd:sensitivities -->
| Sensibilidade | Alterações (eventos, títulos ou datas-membro) | Promovidos | Com indício |
|---|---|---|---|
| df_void | 1 | nenhum | A2 |
| dxc_frc_void | 2 | nenhum | A2 |
| sivb_sbny_zero | 2 | nenhum | A2 |
| unverified_minus30 | 56 | nenhum | nenhum |
| unverified_0 | 56 | nenhum | A2 |
| contingent_nominal | 4 | nenhum | A2 |
| f17_yahoo | 9 | nenhum | A2 |
| current_sector | 250 | nenhum | A2 |
| mrna_excluded | 65 | nenhum | A2 |
| exclude_debt_assumed_zero | 11890 | nenhum | A2 |
| exclude_mcap_fallback | 5124 | nenhum | nenhum |
| hist_delisting_minus30 | 8 | nenhum | A2 |
<!-- /fd:sensitivities -->

## Redundância

<!-- fd:redundancy -->
| Par | Spearman médio | Correlação dos IC |
|---|---|---|
| A1–A3 | 0,76 | 0,75 |
| A1–A2 | 0,65 | 0,76 |
| C1–C2 | 0,60 | 0,68 |
| C2–D3 | -0,57 | -0,77 |
| C1–D3 | -0,53 | -0,72 |
| A2–A3 | 0,52 | 0,62 |
| D1–D2 | 0,47 | 0,70 |
| B1–B2 | -0,43 | -0,90 |
| B2–B3 | 0,43 | 0,85 |
| C2–D1 | 0,41 | -0,08 |
| B2–E1 | -0,30 | -0,71 |
| A1–D3 | -0,28 | -0,66 |
| B1–C3 | 0,28 | -0,04 |
| B1–E1 | 0,26 | 0,71 |
| A1–E1 | 0,26 | 0,67 |
<!-- /fd:redundancy -->

## Horizontes longos (descritivo)

| IC médio | 3M | 6M | 12M | 24M | 36M |
|---|---|---|---|---|---|
| A1 momentum 12-1 | 0,009 | 0,020 | 0,026 | 0,036 | 0,066 |
| A2 momentum 6-1 | 0,018 | 0,036 | 0,024 | 0,018 | 0,045 |
| F1 baixa volatilidade | 0,020 | 0,028 | 0,047 | 0,097 | 0,130 |
| B2 receitas | 0,020 | 0,023 | 0,020 | -0,018 | -0,042 |
| D3 capital próprio/capitalização | -0,026 | -0,038 | -0,056 | -0,093 | -0,115 |

A 24 e 36 meses as observações sobrepõem-se quase por completo e há 2 a 3 períodos independentes. A subida do
IC da baixa volatilidade não é evidência, e o seu melhor quintil rende **menos** do que o universo a 6 meses.
