# Fin Lab — Quantitative Research Backlog

Atualizado: 10 de dezembro de 2026. Investigação experimental, sem ordens reais ou paper trading.

## Experiência — Factor Predictive Analysis
**Estado: executada parcialmente; teste exploratório com subamostra reduzida.**
Objetivo: medir a capacidade de cada indicador individual de antecipar o retorno futuro, separadamente da gestão de carteira.

- Indicadores: ROIC, rentabilidade operacional/ativos, crescimento e aceleração de lucros/receitas, earnings yield, FCF yield, EBIT/EV, momentum, alavancagem, estabilidade e volatilidade.
- Horizontes: 3, 6, 12 e 24 meses.
- Métricas: Spearman IC por data, IC médio e estabilidade, retorno por quintil, diferença top-bottom, top 5/10/20, percentagem acima de SPY/QQQ e universo elegível, precisão e recall das vencedoras (duplicação a 12/24 meses), perdas superiores a 30%, cobertura/missingness.
- Usar filings disponíveis à data, universo histórico, tratamento de deslistagens, identidade de títulos e splits; distinguir retornos brutos dos resultados líquidos de custos. Evitar seleção baseada em resultados futuros; validar em períodos e amostras independentes. Horizontes sobrepostos não são observações independentes.
- Comparar fatores isolados antes de combinar. Preservar todos os resultados, positivos e negativos.

## Backlog de experiências (ordem proposta)
1. QARP — executada em 10/12/2026; necessita replicação com cobertura mais ampla.
2. Factor Predictive Analysis — teste exploratório executado; replicação ampliada pendente.
3. Sector-relative Scoring — executada em amostra reduzida; replicação ampliada pendente.
4. Earnings Acceleration — executada em amostra reduzida (trimestral e TTM); surpresa face a consenso pendente.
5. Quality + Momentum — executada em amostra reduzida; cinco fatores, score 70/30 e filtro de força relativa; replicação ampliada pendente.
6. Dynamic Factor Weighting — próxima experiência exploratória; comparar pesos estáticos e por regimes com regras congeladas e separação temporal; validação ampliada pendente.
7. Portfolio Optimization — pesos, diversificação, reequilíbrio, custos e exposição ao risco.
8. Ensemble Strategy — combinar modelos validados, comparar com cada componente isolado.

## Registo — QARP, 10/12/2026
Fonte: SEC EDGAR Company Facts e Johnbrick123/sp500-data (preços ajustados e composição histórica).
Amostra independente: 150 membros do S&P 500 de 02/01/2013 selecionados por hash, excluindo os 61 nomes da primeira experiência; 110 identificáveis na SEC, 76 com histórico operacional inicial, 39–50 elegíveis por data com todos os fatores (média 45,4). 167 sinais mensais. Limitação: universo fixo de origem, não todo o índice nem sem viés de disponibilidade/sobrevivência; identificadores históricos não integralmente auditados.
Regras: 10 posições equiponderadas, trimestral, 0,10% por execução, USD10k, sinal no fecho anterior, execução no fecho seguinte. Saída quando deixa de ser membro, se cotado. Sem impostos, juros de caixa ou alavancagem. ROIC e EV são proxies; utilização de ações em circulação reportadas à data e preços compatibilizados com splits.

| Modelo | Pesos | CAGR 2013–2025 | MDD | Sharpe | 2026 até 30/11 |
|---|---|---:|---:|---:|---:|
| SPY | buy & hold | 14,56% | -33,70% | 0,89 | 8,01% |
| QQQ | buy & hold | 19,56% | -35,12% | 0,96 | 7,60% |
| Equal Weight | todos elegíveis | 13,93% | -39,36% | 0,87 | 11,20% |
| ROIC | 100% ROIC | 12,26% | -39,17% | 0,73 | 12,58% |
| QARP1 | 50% ROIC + 50% EY | 13,15% | -44,11% | 0,74 | 20,89% |
| QARP2 | 50% ROIC + 50% FCFY | 10,54% | -50,39% | 0,61 | 24,72% |
| QARP3 | 50% ROIC + 50% EBIT/EV | 13,63% | -44,11% | 0,75 | 23,76% |
| QARP4 | 40% ROIC + 30% EY + 30% crescimento | 16,21% | -35,11% | 0,90 | 10,36% |

QARP4 ranking: IC 3/6/12/24 meses 0,024/0,038/0,031/0,050; top10 supera SPY em 50,2%/49,4%/44,4%/43,8% das observações. Retornos médios top10 4,34%/7,98%/14,96%/26,04%, SPY 3,84%/7,29%/15,14%/30,50%. Quintis 12 meses (melhor para pior): 15,12%,16,03%,13,97%,13,01%,18,36%. 52 coortes trimestrais para 3–12 meses, 48 para 24 meses; retornos de ranking brutos, horizontes sobrepostos. Não demonstrou ranking monotónico ou forte capacidade preditiva. QARP4 é hipótese a replicar, não estratégia validada.

## Estado das experiências anteriores
- Intraday mean reversion, momentum e statistical arbitrage: vantagem não demonstrada.
- Cross-sectional momentum e multifactor técnico: não superaram benchmarks no teste de 25 anos.
- Regime Detection/SMA200: redução histórica de drawdown, sem vantagem consistente recente.
- Fatores académicos: profitability e conservative investment promissores; carteiras diversificadas brutas, não equivalentes a 10 ações.
- Quality e ROIC: bons resultados na primeira amostra, não replicados de forma robusta na amostra independente; dependência de vencedoras e viés de disponibilidade.

Critério de avanço: evidência replicável de capacidade preditiva e/ou retorno ajustado ao risco após custos, com benchmarks apropriados; não selecionar modelos apenas pelo melhor backtest retrospectivo. Sem compromisso de desenvolvimento integral ou capital real.

## Registo — Factor Predictive Analysis (teste exploratório)

**Amostra e execução.** A descarga completa do Parquet de preços não terminou corretamente e a sessão de cálculo excedeu o tempo disponível. Recuperados os 50 primeiros símbolos identificáveis na SEC, pela ordem do hash SHA-256 previamente fixada no universo de 150 membros históricos de 02/01/2013; excluídos os 61 nomes da primeira amostra. 34 tinham dados operacionais anuais publicados antes de 01/01/2013. Preços ajustados obtidos diretamente do Yahoo Finance para os 34 nomes e SPY/QQQ. Composição histórica e suspensões de Johnbrick123/sp500-data. 52 coortes trimestrais entre 2013 e 2025 (48 a 24 meses); preços até 30/11/2026. Média de 23,2 a 29,8 empresas por indicador/data; mínimo global 19. Comparação dentro do universo elegível de cada indicador, não amostra comum a todos. Não há ordens nem simulação de carteira: retornos futuros brutos.

**Regras.** Sinal na sessão anterior à primeira sessão de janeiro/abril/julho/outubro, entrada de referência no fecho da primeira sessão. Fim na primeira sessão >= data inicial + 3/6/12/24 meses. Relatórios 10-K/10-Q e alterações, filing date <= sinal, versões mais recentes conhecidas; observações anuais de 320–390 dias; fim fiscal até 550 dias antes do sinal. Para métricas de balanço, datas a ±10 dias do fim fiscal. Retorno = preço ajustado final / inicial − 1. Spearman por coorte com ranks médios em empates; média simples das correlações. Quintis por ordenação decrescente do indicador (desempate ticker); top 5/10/20 e retorno médio de toda a amostra por data. A média do universo é a esperança matemática de uma seleção equiponderada aleatória, sem simulação Monte Carlo. Excluem-se cotações finais ausentes/suspensas (zero nos pares avaliados; não resolve viés do universo inicial).

| Fator | Fórmula, maior score é melhor | IC 3m | IC 6m | IC 12m | IC 24m | Top5 12m | Universo 12m | Top5 24m | Universo 24m |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CashQuality | (CFO − NI) / ativos médios | -0,005 | -0,007 | 0,001 | 0,032 | 20,29% | 13,40% | 32,22% | 25,62% |
| EBIT/EV | EBIT/(capitalização + dívida − caixa) | -0,010 | -0,014 | -0,018 | -0,023 | 14,52% | 13,57% | 28,82% | 25,69% |
| Earnings Yield | NI / capitalização | 0,005 | 0,005 | -0,002 | -0,028 | 14,75% | 13,08% | 29,99% | 25,03% |
| Earnings Acceleration | crescimento normalizado de NI atual − anterior | 0,001 | -0,001 | -0,007 | -0,024 | 11,84% | 13,34% | 22,16% | 25,62% |
| Earnings Growth | (NI atual − anterior) / ativos anteriores | 0,014 | 0,033 | 0,025 | 0,024 | 11,63% | 13,35% | 25,09% | 25,63% |
| FCF Yield | (CFO − CAPEX) / capitalização | -0,007 | -0,017 | -0,038 | -0,034 | 13,81% | 13,36% | 28,22% | 25,32% |
| Low Leverage | −passivo total / ativos | -0,037 | -0,030 | -0,031 | -0,029 | 9,30% | 13,35% | 17,16% | 25,63% |
| Low Volatility | −desvio-padrão de retornos diários, 63 sessões | -0,036 | -0,053 | -0,052 | -0,019 | 10,28% | 13,35% | 22,40% | 25,63% |
| Margin | EBIT / receitas | -0,006 | -0,009 | 0,008 | 0,054 | 11,90% | 13,31% | 24,30% | 24,95% |
| Momentum 12−1 | P[t−21]/P[t−252]−1 | -0,023 | -0,028 | -0,017 | -0,066 | 12,16% | 13,35% | 21,57% | 25,63% |
| Momentum 6−1 | P[t−21]/P[t−126]−1 | 0,015 | -0,018 | 0,011 | -0,044 | 14,44% | 13,35% | 23,65% | 25,63% |
| Profitability | EBIT / ativos médios | 0,009 | 0,015 | 0,019 | 0,054 | 13,98% | 13,35% | 26,25% | 25,63% |
| ROIC | 0,79 × EBIT / média(ativos − passivo corrente − caixa) | 0,032 | 0,049 | 0,070 | 0,130 | 13,20% | 14,23% | 26,20% | 27,49% |
| Revenue Acceleration | crescimento anual receitas atual − anterior | -0,017 | -0,002 | -0,013 | -0,007 | 8,69% | 13,33% | 14,80% | 25,00% |
| Revenue Growth | receitas atuais / anteriores − 1 | 0,020 | 0,066 | 0,081 | 0,113 | 13,97% | 13,35% | 26,69% | 25,01% |
| Stability | −desvio-padrão da rentabilidade operacional de 3 anos | -0,022 | -0,025 | -0,022 | -0,006 | 11,30% | 13,48% | 21,36% | 25,75% |

Capitalização: fecho ajustado por splits Yahoo × ações reportadas, traduzidas pela sequência de splits posterior à data das ações. ROIC e EV são proxies; capital investido deve superar 5% dos ativos médios. Dados anuais, não TTM. Fontes: https://www.sec.gov/search-filings/edgar-application-programming-interfaces ; https://github.com/Johnbrick123/sp500-data ; https://finance.yahoo.com/ .

**CashQuality:** top 5 a 3/6/12/24 meses: 4,70% / 9,23% / 20,29% / 32,22%; universo 3,60% / 6,76% / 13,40% / 25,62%; SPY 3,83% / 7,29% / 15,13% / 30,48%. QQQ 21,30% a 12m e 44,44% a 24m. Quintis a 12m: 21,41%, 10,08%, 7,54%, 16,18%, 13,32%; a 24m: 35,28%, 23,03%, 19,75%, 24,67%, 26,92%. Top 5 supera SPY em 48,46% (base 44,39%) e 46,25% (base 41,71%) a 12/24m. Duplicações a 24m: 10% (base 5,02%), recall 36,36%; perdas >=30%: 12,08% (base 7,78%). Top 5 a 12m: 16,25% vs 14,16% em coortes de 2013–2018 com fim até 31/12/2018; 24,75% vs 13,70% em coortes 2019–2025; 19,30% vs 14,21% nas 13 coortes anuais de janeiro sem sobreposição. IC a 12m ≈ zero, ranking não monotónico; não é uma estratégia validada.

**ROIC e Revenue Growth:** maiores IC a 24m (0,130 e 0,113; IC positivo em 77,08% e 68,75% das coortes). Não demonstraram vantagem no top 5 face ao SPY; ROIC nem ao universo elegível. ROIC top 10 a 24m 34,72% e Revenue Growth 30,88%, contra universos 27,49% e 25,01%. A 12m, IC dos dois muda de negativo nas coortes iniciais para positivo nas recentes.

**Limitações/decisão:** 16 fatores × 4 horizontes, múltiplas comparações; ausência de testes de significância robustos, coortes sobrepostas, subamostra pequena e seleção por disponibilidade histórica, potenciais problemas de identidade e normalização contabilística. CashQuality é um proxy de accruals, não indicador universal de qualidade; pode refletir depreciações, imparidades e capital circulante. Não inferir causalidade nem rentabilidade futura. Preservar todos os fatores e priorizar replicação ampla, análise relativa ao setor e qualidade dos accruals; não inverter sinais negativos retrospetivamente sem teste independente. Próxima hipótese acordada no backlog: Sector-relative Scoring; Earnings Acceleration permanece pendente para avaliação mais completa (TTM/trimestral, surpresa de resultados).

## Registo — Sector-relative Scoring (10/12/2026)
**Estado:** executado em subamostra exploratória; replicação ampliada pendente. Próxima experiência no backlog: Earnings Acceleration (TTM/trimestral, aceleração e surpresa de resultados). As restantes hipóteses mantêm-se.

**Amostra e regras:** reconstrução da mesma amostra de 34 empresas do Factor Predictive Analysis, 52 coortes trimestrais 2013–2025; 48 coortes completas a 24 meses, preços até 30/11/2026. Cotações ajustadas Yahoo, membership e suspensões Johnbrick123/sp500-data, SEC Company Facts e SEC Submissions. SIC atual da SEC, mapeado segundo Siccodes5.zip e Siccodes12.zip (https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/); não é SIC histórico point-in-time. FF5: Cnsmr 11, Other 8, HiTec 6, Manuf 6, Hlth 3. FF12: NoDur 6, BusEq 6, Shops 5, Other 4, Money 4, Utils 3, Hlth 3, Manuf 2, Enrgy 1. Universo por coorte 29–34 antes dos filtros de cada modelo; todos os indicadores exigidos pelo modelo disponíveis. Mesma elegibilidade para as quatro variantes de cada modelo. Sem ordens, custos ou carteira contínua.

**Método:** calcular percentil global G e percentil do grupo L por indicador (rank ascendente médio em empates dividido por n−1). Score por indicador = (1−alpha)G + alpha L; alpha=0 global, 1 FF5, 0,5 híbrido FF5, 1 FF12. Para grupos com menos de 3 empresas elegíveis, alpha=0. Score do modelo é soma ponderada dos percentis; desempate por ticker ascendente. QARP1=50% ROIC + 50% EY; QARP2=50% ROIC + 50% FCFY; QARP3=50% ROIC + 50% EBIT/EV; QARP4=40% ROIC + 30% EY + 30% crescimento NI normalizado por ativos anteriores. Fórmulas financeiras e horizonte de retorno iguais ao registo anterior. Não existem cotas setoriais explícitas. Empates no topo dos grupos podem favorecer ordem alfabética. Retornos médios por coorte equiponderados; IC Spearman médio por coorte; Top5 e Top10 calculados separadamente. Sem perdas de cotação final nos pares avaliados.

### Top 5: retornos futuros médios brutos (%)
Cada célula contém Global / FF5 / Híbrido / FF12. SPY 3/6/12/24m: 3,834 / 7,291 / 15,130 / 30,484; QQQ: 5,105 / 10,058 / 21,301 / 44,441.

| Modelo | 3m | 6m | 12m | 24m |
|---|---|---|---|---|
| ROIC | 3,935 / 3,927 / 3,859 / 4,444 | 7,266 / 7,484 / 7,111 / 8,187 | 13,203 / 15,626 / 14,313 / 16,559 | 26,195 / 32,995 / 32,065 / 34,590 |
| CashQuality | 4,702 / 4,635 / 4,450 / 4,130 | 9,234 / 9,229 / 9,190 / 7,996 | 20,291 / 18,025 / 19,938 / 17,342 | 32,217 / 29,869 / 34,535 / 30,801 |
| RevenueGrowth | 3,612 / 3,264 / 3,294 / 2,337 | 6,948 / 6,417 / 6,146 / 5,107 | 13,971 / 12,418 / 11,503 / 10,329 | 26,694 / 24,946 / 22,922 / 20,093 |
| Profitability | 3,980 / 4,063 / 4,320 / 3,936 | 7,470 / 7,532 / 8,018 / 7,030 | 13,977 / 14,804 / 15,846 / 14,329 | 26,254 / 32,746 / 34,879 / 31,721 |
| QARP1 | 3,843 / 3,452 / 3,970 / 3,961 | 7,515 / 6,033 / 6,990 / 6,736 | 13,777 / 13,480 / 13,886 / 13,027 | 28,601 / 32,791 / 31,287 / 29,057 |
| QARP2 | 4,271 / 4,462 / 4,066 / 4,534 | 7,686 / 7,116 / 6,886 / 7,396 | 14,787 / 13,751 / 12,899 / 14,926 | 28,538 / 29,463 / 28,098 / 27,694 |
| QARP3 | 4,158 / 3,528 / 3,760 / 3,923 | 7,978 / 6,288 / 6,898 / 6,183 | 14,796 / 13,575 / 11,861 / 13,344 | 28,932 / 30,657 / 27,710 / 27,727 |
| QARP4 | 3,785 / 3,358 / 3,727 / 3,554 | 6,623 / 5,925 / 6,462 / 6,562 | 13,426 / 11,176 / 12,797 / 13,034 | 29,924 / 27,924 / 27,593 / 28,238 |

### IC médio a 24m (Global / FF5 / Híbrido / FF12)
ROIC 0,130 / 0,076 / 0,102 / 0,094; CashQuality 0,032 / 0,013 / 0,020 / 0,000; RevenueGrowth 0,113 / 0,060 / 0,091 / 0,030; Profitability 0,054 / 0,015 / 0,035 / 0,032; QARP1 0,075 / 0,048 / 0,067 / 0,043; QARP2 0,045 / 0,054 / 0,073 / 0,101; QARP3 0,080 / 0,038 / 0,050 / 0,043; QARP4 0,059 / 0,014 / 0,036 / 0,017.

### Diagnósticos Top5 a 24m
| Modelo | Retorno | Supera SPY | Supera QQQ | Duplica | Perde >=30% | Grupos FF5 médios |
|---|---:|---:|---:|---:|---:|---:|
| Profitability global | 26,254% | 47,083% | 41,250% | 3,333% | 8,333% | 2,333 |
| Profitability híbrido | 34,879% | 52,500% | 41,667% | 7,083% | 2,083% | 3,750 |
| ROIC global | 26,195% | 47,500% | 40,833% | 3,333% | 8,333% | 2,167 |
| ROIC FF5 | 32,995% | 52,500% | 43,333% | 6,667% | 2,500% | 4,729 |
| ROIC FF12 | 34,590% | 54,583% | 45,417% | 6,667% | 5,833% | 4,729 |
| CashQuality global | 32,217% | 46,250% | 37,500% | 10,000% | 12,083% | 3,271 |
| CashQuality híbrido | 34,535% | 47,917% | 38,750% | 9,583% | 11,250% | 3,896 |

Profitability híbrido top5 a 12m: 15,846% vs universo 13,350%; em 2013–2018 (20 coortes com fim <=31/12/2018): 16,660% vs 14,391%; em 2019–2025 (28 coortes): 15,806% vs 13,367%. SPY nas duas divisões 14,131% e 17,226%. A 24m top10 Profitability híbrido 25,834%, universo 25,631%, demonstrando sensibilidade ao número de posições. ROIC global top10 34,717%, FF12 top10 28,174%. Normalizar por setor não melhora universalmente o ranking: diminui IC a 24m em 7/8 modelos no FF5 (QARP2 melhora), mas melhora alguns top5 e diversificação. Não se demonstrou significância estatística. Limitações: universo reduzido e selecionado por disponibilidade, SIC atual, classes pequenas, empates, horizontes sobrepostos, múltiplas comparações, mesmos dados explorados repetidamente e ausência de custos/portefólio. Não é uma estratégia validada. Preservar global e setorial como componentes alternativos; não otimizar pesos a partir destes resultados sem amostra nova.


## Registo — Earnings Acceleration (10/12/2026)
**Estado:** executada em subamostra exploratória; replicação e dados de surpresa de resultados face a estimativas contemporâneas pendentes. Próxima experiência: Quality + Momentum. Preservar todas as hipóteses restantes.

**Amostra e fontes.** Mesmos 34 símbolos do Factor Predictive Analysis: DLTR MA EXPE NRG GL YUM ZBH WY JBL AON A BBWI PM PEG APH FAST SYK FSLR MKC TSN HAS CRM MMM DG BEN NBR PNR EBAY GE WU VIAV CAG OKE GIS. SEC Company Facts, Yahoo Finance (preços ajustados, 02/01/2009–30/11/2026), composição histórica em Johnbrick123/sp500-data (membership_intervals.parquet). 52 coortes trimestrais 2013–2025; 48 com horizonte completo a 24m. Membros elegíveis antes de filtros: 29–34; cobertura média por fator: 23,7–30,3, mínimo absoluto 17. Não foram reaplicados os filtros de suspensão da experiência anterior; exigiu-se cotação válida inicial e final (zero faltas entre pares avaliados). Universo de origem por disponibilidade dos dados, não todo o S&P 500.

**Construção point-in-time.** Na sessão anterior à primeira sessão de cada trimestre civil, considerar apenas 10-K/10-Q e amendments com filed <= data de sinal. Para cada intervalo início/fim, escolher versão mais recentemente publicada; desempate por prioridade de tag. Tags NI: NetIncomeLoss, ProfitLoss, NetIncomeLossAvailableToCommonStockholdersBasic; EBIT proxy: OperatingIncomeLoss; receitas: RevenueFromContractWithCustomerExcludingAssessedTax, Revenues, SalesRevenueNet; CFO: NetCashProvidedByUsedInOperatingActivities; ativos: Assets. Unidade USD. Trimestre direto 70–110 dias (preferência por duração mais próxima de 91); se ausente, subtrair observação acumulada anterior com mesmo início e fim 70–110 dias antes, a partir de intervalo de 150–390 dias. Preferir trimestre direto. Trimestres contíguos por distância 70–110 dias, mais próxima de 91; último trimestre com fim até 180 dias antes do sinal. Ativos alinhados ao fim fiscal ±10 dias. Cada indicador utiliza a sua última série disponível; as datas podem diferir entre fatores. Para margens, EBIT e receitas com fim trimestral coincidente, receitas positivas. Sem utilização de estimativas de analistas.

**Fórmulas.** q=último trimestre disponível; X=NI, EBIT ou CFO. G_Q(q)=[X(q)−X(q−4)]/Assets(q−4); A_Q(q)=G_Q(q)−G_Q(q−1). G_TTM(q)=[soma(X[q:q−3])−soma(X[q−4:q−7])]/Assets(q−4); A_TTM(q)=G_TTM(q)−G_TTM(q−1). Para receitas: G_Q=Rev(q)/Rev(q−4)−1; G_TTM=soma(Rev[q:q−3])/soma(Rev[q−4:q−7])−1; aceleração é a diferença face ao crescimento calculado um trimestre antes. Margem Q=EBIT/receitas; margem TTM=soma EBIT/soma receitas. Expansão da margem=M(q)−M(q−4); aceleração=diferença entre expansão atual e anterior. Composite Q/TTM: média de percentis globais (25% cada) de aceleração NI, receitas, margens e CFO com todos disponíveis. Percentis com rank médio em empates; maior score é melhor; desempate por ticker.

**Avaliação.** Entrada de referência no fecho da primeira sessão do trimestre; retorno ajustado até primeira sessão >= data inicial + 3/6/12/24 meses. Top5 e Top10 equiponderados por coorte, retornos médios brutos; benchmark SPY e QQQ no mesmo intervalo. Universo = média dos retornos elegíveis de cada indicador, equivalente à esperança de uma seleção aleatória. IC=Spearman médio por coorte. Mínimo 15 empresas com retorno disponível por coorte. Sem carteira contínua, ordens, impostos ou custos. Coortes sobrepostas.

### Resultados completos — retorno Top5 acumulado bruto e IC
| Indicador | 3m | 6m | 12m | 24m | IC 12m | IC 24m |
|---|---:|---:|---:|---:|---:|---:|---:|
| SPY | 3,834 | 7,291 | 15,130 | 30,484 | — | — |
| QQQ | 5,105 | 10,058 | 21,301 | 44,441 | — | — |
| CashFlowAccel_Q | 4,125 | 8,206 | 15,765 | 29,825 | 0,012 | 0,028 |
| CashFlowAccel_TTM | 3,439 | 6,892 | 12,805 | 27,191 | -0,039 | 0,002 |
| CashFlowGrowth_Q | 3,875 | 8,136 | 14,789 | 27,698 | 0,005 | 0,048 |
| CashFlowGrowth_TTM | 4,497 | 8,283 | 16,374 | 29,660 | 0,034 | 0,054 |
| Composite_Q | 3,739 | 7,374 | 14,563 | 28,093 | -0,011 | 0,022 |
| Composite_TTM | 3,944 | 7,322 | 12,949 | 24,500 | -0,032 | 0,003 |
| EBITAccel_Q | 3,813 | 7,901 | 15,189 | 28,693 | -0,015 | 0,007 |
| EBITAccel_TTM | 3,741 | 6,987 | 12,938 | 22,289 | -0,030 | -0,012 |
| EBITGrowth_Q | 4,280 | 7,702 | 15,275 | 28,047 | 0,021 | 0,068 |
| EBITGrowth_TTM | 4,541 | 8,854 | 15,637 | 27,462 | 0,018 | 0,070 |
| EarningsAccel_Q | 3,484 | 6,672 | 14,103 | 26,294 | 0,003 | 0,014 |
| EarningsAccel_TTM | 3,868 | 6,993 | 12,954 | 26,732 | -0,033 | -0,014 |
| EarningsGrowth_Q | 4,407 | 6,978 | 13,851 | 27,007 | -0,013 | 0,026 |
| EarningsGrowth_TTM | 3,520 | 7,645 | 15,351 | 28,912 | -0,008 | 0,022 |
| MarginAccel_Q | 3,907 | 7,161 | 14,527 | 28,369 | -0,023 | 0,005 |
| MarginAccel_TTM | 3,725 | 7,306 | 14,356 | 28,165 | -0,027 | -0,020 |
| MarginExpand_Q | 3,375 | 5,844 | 12,567 | 23,571 | -0,022 | -0,002 |
| MarginExpand_TTM | 3,602 | 6,910 | 13,110 | 24,503 | -0,046 | -0,022 |
| RevenueAccel_Q | 3,716 | 5,566 | 12,161 | 22,541 | -0,044 | -0,016 |
| RevenueAccel_TTM | 2,667 | 5,158 | 11,475 | 18,620 | -0,014 | 0,031 |
| RevenueGrowth_Q | 3,748 | 6,827 | 15,553 | 28,747 | 0,032 | 0,086 |
| RevenueGrowth_TTM | 4,298 | 8,068 | 15,664 | 29,093 | 0,042 | 0,100 |

**Diagnóstico.** 8/22 superaram SPY a 12m; nenhum a 24m, nenhum QQQ em qualquer horizonte. CFO growth TTM: 12m 16,374% vs universo 13,931%, SPY 15,130%; 51,154% das ações top5 superaram SPY vs 45,019% no universo; 24m 29,660% vs universo 26,791%, SPY 30,484%; frequência perdas >=30% 7,917% vs 8,864%. A 12m, 20 coortes 2013–2018 (fim <=31/12/2018): 16,195% vs universo 13,942% e SPY 14,131%; 28 coortes 2019–2025: 16,768% vs universo 15,081% e SPY 17,226%; 13 coortes janeiro: 17,932% vs universo 14,788% e SPY 15,631%. Top10 a 12m 13,875%, abaixo da média do universo. RevenueGrowth_TTM maior IC a 24m (0,100), seguido de RevenueGrowth_Q (0,086), EBITGrowth_TTM (0,070), EBITGrowth_Q (0,068), CFOGrowth_TTM (0,054). Aceleração dos lucros e receitas não demonstrou vantagem. Composite Q/TTM não supera SPY a 12/24m. Cash Quality anterior mantém vantagem exploratória superior a 12m (20,291%); não é o mesmo indicador que crescimento CFO, e universos elegíveis diferem.

**Limitações e decisão.** 22 fatores × 4 horizontes, amostra pequena e repetidamente explorada, sem controlo formal de múltiplas comparações ou significância robusta. Distinções contabilísticas, restatements conhecidos na data, diferentes tags, reconstrução de trimestres e potenciais reorganizações/splits de entidades afetam comparabilidade. Não confundir aceleração histórica com surpresa face ao consenso. Preservar CashFlowGrowth_TTM, EBITGrowth_TTM e RevenueGrowth_TTM como candidatos complementares, sem afirmar vantagem validada. Próxima hipótese do backlog: Quality + Momentum (testar integração com fatores promissores sem otimização retrospetiva; comparação com cada componente isolado, validação em amostra diferente). Earnings surprise / PEAD permanece hipótese pendente.


## Registo — Quality + Momentum (10/12/2026)
**Estado:** executada; próxima experiência Dynamic Factor Weighting. Nenhuma ordem real ou paper executada.

**Dados e universo:** mesmos 34 tickers da experiência Earnings Acceleration. SEC Company Facts, Yahoo Finance adjusted close 02/01/2009–30/11/2026, membership_intervals.parquet e no_trade_days.csv do Johnbrick123/sp500-data; classificações SIC atuais recolhidas na experiência anterior, mapeamento Fama–French 5 e 12 indústrias. Requerer membro histórico na data de sinal, preços na data de sinal e execução, excluir suspensões registadas nessas datas. Sinal no fecho da sessão anterior à primeira sessão de cada trimestre civil (jan, abr, jul, out); 52 coortes 2013–2025; 48 coortes completas a 24m. Para cada modelo usar a intersecção dos dados disponíveis para indicador fundamental e ambos os momenta; universo não necessariamente igual entre modelos. As regras contabilísticas e reconstrução trimestral seguem as experiências anteriores: data filed <= sinal, versões mais recentes conhecidas, prioridade de tag no desempate, ativos/balanços alinhados ±10 dias; anual 320–390 dias, intervalo mais próximo de 364 dias, último ano até 550 dias; trimestre 70–110 dias, reconstrução por diferença YTD de 150–390 dias, último trimestre até 180 dias. CFO Growth exige cadeia de nove trimestres disponíveis.

**Fatores:** CQ=(CFO anual−NI anual)/média dos ativos dos dois últimos fins de ano fiscal; Profitability=OperatingIncomeLoss/ativos médios, score 50% percentil global + 50% dentro de FF5; ROIC proxy=0,79×OperatingIncomeLoss/média de (ativos−passivo corrente−caixa), denominador >5% dos ativos médios, percentil dentro de FF12; CFO Growth TTM=(soma CFO q..q−3−soma CFO q−4..q−7)/ativos(q−4); Revenue Growth=receitas anuais atuais/receitas ano anterior−1, denominador positivo. Nos grupos com <3 nomes elegíveis, substituir percentil local pelo global. Para todos os ranks, empates recebem rank médio, percentil rank/(n−1), maior score melhor, desempate final ticker ascendente.

**Momentum e regras exatas:** i=índice da sessão de sinal no calendário SPY/QQQ. M12=P[i−21]/P[i−252]−1. M6Rel=P[i−21]/P[i−126]−SPY[i−21]/SPY[i−126]. Usar preços ajustados. Base=score fundamental; Blend=0,7×score fundamental+0,3×percentil global M12; Filter=score fundamental, excluindo M6Rel<=0; Mom (controlo preditivo)=percentil global M12. Selecionar top5, ou top10 no teste de sensibilidade, desempate ticker. Slots não preenchidos ficam em caixa a 0%. Equal=todo o universo elegível do fator, sem filtro momentum.

**Simulação:** USD10.000, long-only, sem alavancagem; execução no fecho da primeira sessão trimestral seguinte ao sinal; pesos alvo iguais por slot. Custos 0,10% da soma dos notionals absolutos comprados e vendidos, incluindo saída forçada; escala proporcional dos alvos para reservar custos, caixa residual sem juros. Ações que deixam de ser membros são vendidas na primeira sessão cotada não suspensa em que já não são membros; posições sem cotação/suspensas ficam marcadas ao último preço e bloqueadas (não ocorreram missing position-days nestes resultados). Sem impostos, FX ou liquidação final. SPY/QQQ buy-and-hold com custo inicial. CAGR calculado em anos calendário fracionários; drawdown diário desde máximo anterior; Sharpe diário anualizado sqrt(252), taxa sem risco zero. Períodos independentes começam USD10k. 2026 é retorno acumulado jan–30/11, não anualizado.

### Carteira 5 posições, 2013–2025
| Fator | Modo | Capital final USD | CAGR % | DD % | Sharpe | Turnover anual compras+vendas | 2026 % |
|---|---|---:|---:|---:|---:|---:|---:|
| SPY | Hold | 58420,53 | 14,55 | -33,72 | 0,89 | 0,08 | 8,01 |
| QQQ | Hold | 101880,24 | 19,56 | -35,12 | 0,96 | 0,08 | 7,60 |
| CQ | Base | 72032,15 | 16,41 | -47,30 | 0,77 | 1,72 | 3,18 |
| CQ | Blend | 66918,21 | 15,75 | -36,13 | 0,78 | 2,97 | -4,24 |
| CQ | Filter | 36718,50 | 10,53 | -37,22 | 0,58 | 4,52 | -19,84 |
| CQ | Equal | 50359,25 | 13,25 | -37,34 | 0,82 | 0,48 | 3,95 |
| Profitability | Base | 71597,34 | 16,36 | -35,59 | 0,94 | 0,57 | 10,76 |
| Profitability | Blend | 66457,23 | 15,69 | -29,47 | 0,91 | 1,75 | -0,01 |
| Profitability | Filter | 35608,95 | 10,27 | -34,15 | 0,62 | 3,86 | -6,01 |
| Profitability | Equal | 50182,63 | 13,22 | -37,63 | 0,82 | 0,42 | 4,71 |
| ROIC | Base | 69338,71 | 16,07 | -42,70 | 0,88 | 0,71 | 3,55 |
| ROIC | Blend | 60528,67 | 14,86 | -45,20 | 0,84 | 1,74 | 13,41 |
| ROIC | Filter | 54617,37 | 13,96 | -32,09 | 0,79 | 3,96 | -8,33 |
| ROIC | Equal | 56114,77 | 14,20 | -37,59 | 0,88 | 0,45 | 3,08 |
| CFO Growth | Base | 72293,69 | 16,44 | -31,49 | 0,84 | 3,52 | -2,24 |
| CFO Growth | Blend | 75426,85 | 16,82 | -32,69 | 0,88 | 3,68 | 4,80 |
| CFO Growth | Filter | 59192,90 | 14,67 | -28,28 | 0,78 | 4,34 | -13,64 |
| CFO Growth | Equal | 51852,70 | 13,50 | -36,74 | 0,83 | 0,50 | 2,43 |
| Revenue Growth | Base | 47675,88 | 12,77 | -36,46 | 0,67 | 1,60 | -1,32 |
| Revenue Growth | Blend | 41983,67 | 11,67 | -34,49 | 0,66 | 2,27 | 7,84 |
| Revenue Growth | Filter | 64224,12 | 15,39 | -29,69 | 0,81 | 3,95 | -15,97 |
| Revenue Growth | Equal | 49956,71 | 13,18 | -36,53 | 0,82 | 0,48 | 4,71 |

### CAGR por subperíodo (Base / Blend / Filter)
| Fator | 2013–16 | 2017–20 | 2021–25 |
|---|---|---|---|
| SPY | 13,50 | 15,67 | 14,66 |
| QQQ | 16,63 | 28,32 | 15,42 |
| CQ | 18,43 / 10,36 / 9,81 | 15,90 / 19,52 / 9,48 | 14,80 / 16,60 / 11,45 |
| Profitability | 15,34 / 14,10 / 9,64 | 19,30 / 21,30 / 11,52 | 15,27 / 12,84 / 10,04 |
| ROIC | 17,50 / 14,59 / 11,42 | 11,35 / 13,64 / 11,02 | 19,27 / 16,59 / 18,96 |
| CFO Growth | 15,06 / 16,74 / 12,49 | 17,96 / 17,74 / 15,56 | 16,51 / 16,28 / 15,86 |
| Revenue Growth | 9,88 / 8,82 / 16,14 | 16,62 / 18,68 / 20,10 | 11,99 / 8,72 / 11,36 |

### Sensibilidade (CAGR %, 10 posições; Base / Blend / Filter)
CQ 12,96 / 14,07 / 10,79; Profitability 12,30 / 11,73 / 11,52; ROIC 13,79 / 14,02 / 11,76; CFO Growth 14,38 / 15,15 / 12,64; Revenue Growth 14,87 / 14,55 / 10,24. CFO Blend 10 ações DD -28,19%, Sharpe 0,88. 
Custos 0 / 0,10 / 0,25 / 0,50% (5 ações): CFO Blend 17,26 / 16,82 / 16,18 / 15,11; Profitability Base 16,42 / 16,36 / 16,26 / 16,09; Profitability Blend 15,90 / 15,69 / 15,39 / 14,88; Revenue Filter 15,85 / 15,39 / 14,70 / 13,57. Benchmark SPY a custo 0,10% 14,55%.

### Seleção Top5: retornos médios brutos por coorte, 3/6/12/24 meses
| Fator | Modo | 3M | 6M | 12M | 24M | IC 24M | Supera SPY 24M % | Duplica 24M % | Perda >=30% 24M % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SPY | Hold | 3,834 | 7,291 | 15,130 | 30,484 | — | — | — | — |
| QQQ | Hold | 5,105 | 10,058 | 21,301 | 44,441 | — | — | — | — |
| CQ | Base | 4,702 | 9,234 | 20,291 | 32,217 | 0,032 | 46,25 | 10,00 | 12,083 |
| CQ | Blend | 4,486 | 8,461 | 17,822 | 29,294 | 0,005 | 46,25 | 7,50 | 9,583 |
| CQ | Filter | 3,232 | 5,377 | 13,153 | 22,074 | -0,099 | 37,917 | 4,583 | 9,167 |
| Profitability | Base | 4,320 | 8,018 | 15,846 | 34,879 | 0,035 | 52,50 | 7,083 | 2,083 |
| Profitability | Blend | 4,152 | 7,867 | 16,248 | 32,721 | 0,013 | 51,25 | 6,667 | 3,333 |
| Profitability | Filter | 3,007 | 5,395 | 13,039 | 28,877 | 0,075 | 47,50 | 5,833 | 7,50 |
| ROIC | Base | 4,444 | 8,187 | 16,559 | 34,590 | 0,094 | 54,583 | 6,667 | 5,833 |
| ROIC | Blend | 4,109 | 7,235 | 15,707 | 32,234 | 0,069 | 51,25 | 6,667 | 3,333 |
| ROIC | Filter | 3,872 | 6,756 | 13,962 | 29,185 | 0,097 | 47,50 | 6,25 | 5,00 |
| CFO Growth | Base | 4,497 | 8,283 | 16,374 | 29,660 | 0,055 | 50,417 | 5,833 | 7,917 |
| CFO Growth | Blend | 4,553 | 8,319 | 15,170 | 30,324 | 0,042 | 50,00 | 5,417 | 5,833 |
| CFO Growth | Filter | 4,030 | 7,091 | 14,413 | 28,128 | 0,035 | 44,062 | 5,417 | 6,771 |
| Revenue Growth | Base | 3,612 | 6,948 | 13,971 | 26,694 | 0,113 | 41,667 | 5,417 | 11,25 |
| Revenue Growth | Blend | 3,355 | 6,642 | 13,849 | 27,082 | 0,100 | 43,75 | 5,00 | 10,00 |
| Revenue Growth | Filter | 4,279 | 6,852 | 16,398 | 32,546 | 0,140 | 50,833 | 6,25 | 7,50 |

Avaliação preditiva: selecionar no fecho da primeira sessão trimestral, medir até primeira sessão >= data inicial + horizonte. Não há custos nesta análise. IC de Filter é sobre o subconjunto aprovado pelo filtro, não diretamente comparável ao IC global. Sem observações selecionadas em falta no fim dos horizontes. 52/52/52/48 coortes respetivamente. CFO filter uma coorte com apenas quatro ações (slot vazio em caixa); percentagens de vencedoras/perdedoras calculadas entre ações selecionadas. Mom isolado a 12/24m: CQ 12,380/22,010; Profitability 12,164/21,565; ROIC 12,654/23,161; CFO 13,756/24,797; Revenue 12,290/20,725. Revenue Filter 12m supera universo nos dois subperíodos (2013–2018: 15,684 vs 14,549; 2019–2025: 16,804 vs 13,383), e nas 13 coortes anuais (17,355 vs 14,074, SPY 15,631), mas a carteira trimestral 2021–25 ficou abaixo SPY e 2026 perdeu 15,97%.

**Decisão:** CFO Blend candidato a carteira trimestral (supera SPY nos três subperíodos e com 10 posições no período completo; não em 2026); Profitability Blend candidato a redução de drawdown (não domina a base); Revenue Filter candidato a seleção preditiva, não filtro geral. Momentum não melhora universalmente os fatores: 1/5 blends melhorou CAGR face à base e 1/5 filtros melhorou CAGR face à base. 10/15 configurações top5 superaram SPY no período completo; nenhuma QQQ. Forte sensibilidade à concentração e resultados recentes fracos; amostra muito pequena, disponibilidade/sobrevivência, SIC contemporâneo, histórico de identidade não integralmente auditado, várias hipóteses reutilizam mesmos dados; sem teste verdadeiramente independente nem significância formal, custos simplificados. A vantagem incremental do blend CFO é só 0,38 pp, não demonstra robustez. Próximo teste Dynamic Factor Weighting: começar por regras pré-fixadas de regime (SPY acima/abaixo SMA200, volatilidade 63 sessões), comparar com pesos estáticos e igual universo, não usar retornos futuros para definir pesos. Se estimar pesos, walk-forward apenas sobre retornos já maturados; reservar período/amostra nova. Portfolio Optimization e Ensemble continuam pendentes.

## Experiência — Dynamic Factor Weighting (v6, 2026-12-10)

### Protocolo replicável
- Mesmas 34 ações do teste QM, 15–27 elegíveis por data (média 21,7). 56 avaliações trimestrais entre 2013 e 2026, 52 em 2013–2025. Fonte: SEC companyfacts, Yahoo Chart preços ajustados, composição histórica e suspensões de Johnbrick123/sp500-data, SIC contemporâneo e Fama–French FF5/FF12. Universo comum: exigir as seis métricas abaixo; pertencer ao índice no fecho da sessão anterior, preços presentes e sem suspensão na sessão anterior e na execução. A carteira não é uma replicação do universo integral do S&P 500.
- Fundamentos: filings 10-K/Q e alterações, publicados até sessão anterior; seleciona versão mais recente publicada até essa data por intervalo e tag (prioridade de tags em empate). Ano fiscal duração 320–390 dias; precedente 320–400 dias; máximo 550 dias de antiguidade; balanços no fim fiscal ±10 dias. Trimestres diretos 70–110 dias, reconstruídos se necessário por diferença de acumulados com mesmo início; cadeia de nove trimestres com distâncias 70–110 dias, data final até 180 dias. Ajustes e rácios conforme v4/v5.
- Profitability = EBIT aproximado por OperatingIncomeLoss / média de ativos atuais e anteriores; ROIC = 0,79*EBIT / média de (ativos − passivo corrente − caixa), exigindo capital >5% dos ativos médios. Cash Quality = (CFO anual − resultado líquido anual)/ativos médios. CFO Growth = (CFO TTM − CFO TTM do ano anterior)/ativos no fim do trimestre homólogo anterior. Revenue Growth = receitas anuais/receitas anuais anteriores − 1. Momentum = preço ajustado t−21 / preço ajustado t−252 − 1. Todos os percentis calculados no universo comum; rank médio em empates, dividido por n−1 (ordem crescente). Profitability: metade percentil global, metade FF5; ROIC: percentil FF12; ambos com fallback global se grupo <3 empresas. Demais globais.
- Componentes Q=(Profitability+ROIC)/2; C=(Cash Quality+CFO Growth)/2; G=Revenue Growth; M=Momentum (cada termo é percentil). Pesos Q/C/G/M: Bull 25/20/30/25; Bear 40/40/15/5; Recovery 25/20/25/30; Sideways 35/30/25/10. Static = 31,25/27,50/23,75/17,50 (média não ponderada da matriz, não da frequência observada); EqualFactors=25/25/25/25. CFOBlend = 70% percentil CFO Growth + 30% percentil Momentum.
- Regime no fecho anterior ao primeiro dia de negociação de cada trimestre: SPY preço ajustado acima SMA50 e SMA200 e desvio-padrão amostral dos 63 retornos diários × sqrt(252) <=20%: Bull; preço <= ambas: Bear; preço <=SMA200 e >SMA50: Recovery; restante: Sideways. Sem cash overlay, sem short ou alavancagem. Regimes históricos 33 Bull, 8 Bear, 11 Sideways, zero Recovery. Em 2026 Bull/Bear/Bull/Bull.
- Selecionar top5 (alternativa top10) pelo score descendente, desempate ticker alfabético. Equal investe em todos os elegíveis. Executar no fecho da primeira sessão trimestral (Jan/Abr/Jul/Out), pesos iguais; capital USD 10k, taxa 0,10% por valor negociado em compras e vendas. Dimensionar alvos proporcionalmente após estimar custos; caixa residual sem remuneração. Se título sai da composição, vende no primeiro fecho disponível sem suspensão após saída. Sem cotações em falta durante posições nos resultados apresentados. ETFs buy-and-hold, custo inicial igual, sem liquidação final. Drawdown diário, Sharpe diário anualizado (rf=0), turnover compras+vendas por valor da carteira anualizado; saída forçada tem custo mas não entra no turnover reportado. Sem impostos, FX ou slippage adicional.

### Carteira 5 posições 2013–2025 (USD)
| Modelo | Capital final | CAGR % | DD % | Sharpe | Turnover | Jan–nov 2026 % |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 58420,55 | 14,55 | -33,72 | 0,89 | 0,08 | 8,01 |
| QQQ | 101880,17 | 19,56 | -35,12 | 0,96 | 0,08 | 7,60 |
| Equal | 58107,84 | 14,50 | -35,88 | 0,88 | 0,56 | -0,02 |
| Static | 68971,79 | 16,02 | -28,14 | 0,89 | 2,41 | 3,42 |
| EqualFactors | 71602,65 | 16,36 | -28,30 | 0,88 | 2,63 | 3,42 |
| Dynamic | 61442,80 | 15,00 | -28,09 | 0,83 | 2,49 | 3,42 |
| CashQuality | 79102,86 | 17,25 | -43,79 | 0,81 | 1,91 | 3,18 |
| Profitability | 73358,34 | 16,57 | -32,59 | 0,93 | 0,92 | 7,07 |
| ROIC | 49067,61 | 13,02 | -41,21 | 0,74 | 0,79 | 6,19 |
| CFOGrowth | 76478,47 | 16,95 | -28,25 | 0,88 | 3,26 | -2,24 |
| RevenueGrowth | 52008,30 | 13,53 | -35,19 | 0,71 | 1,72 | -1,32 |
| CFOBlend | 92210,01 | 18,64 | -28,86 | 0,97 | 3,25 | 0,41 |
| M12 | 42967,04 | 11,87 | -29,13 | 0,66 | 3,52 | -7,73 |

### CAGR por subperíodo e sensibilidade a 10 posições
| Modelo | 2013–16 | 2017–20 | 2021–25 | 10 ações CAGR | 10 ações DD |
|---|---:|---:|---:|---:|---:|
| SPY | 13,50 | 15,67 | 14,66 | 14,55 | -33,72 |
| QQQ | 16,63 | 28,32 | 15,42 | 19,56 | -35,12 |
| Equal | 14,09 | 18,18 | 12,02 | 14,50 | -35,88 |
| Static | 11,71 | 18,61 | 17,60 | 14,33 | -31,73 |
| EqualFactors | 13,86 | 18,18 | 17,06 | 14,86 | -31,84 |
| Dynamic | 12,97 | 17,71 | 14,60 | 15,33 | -33,35 |
| CashQuality | 14,78 | 22,26 | 14,78 | 15,28 | -37,85 |
| Profitability | 9,86 | 21,63 | 18,55 | 12,09 | -37,57 |
| ROIC | 8,99 | 10,63 | 18,65 | 13,54 | -39,50 |
| CFOGrowth | 16,44 | 20,90 | 14,44 | 16,39 | -27,44 |
| RevenueGrowth | 8,88 | 20,28 | 11,98 | 15,62 | -30,46 |
| CFOBlend | 18,88 | 22,38 | 15,60 | 15,28 | -31,85 |
| M12 | 5,08 | 19,86 | 10,67 | 14,01 | -36,04 |

Custos 0/0,10/0,25/0,50% (CAGR): Static 16,30/16,02/15,60/14,91; EqualFactors 16,66/16,36/15,90/15,14; Dynamic 15,28/15,00/14,57/13,85; CFOBlend 19,03/18,64/18,07/17,11.

### Predição Top5 por coorte, retornos médios brutos
| Modelo | 3M | 6M | 12M | 24M | IC 24M | Supera SPY 24M % | Duplica 24M % | Perde >=30% 24M % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SPY | 3,834 | 7,291 | 15,130 | 30,484 | — | — | — | — |
| QQQ | 5,105 | 10,058 | 21,301 | 44,441 | — | — | — | — |
| Equal | 3,906 | 7,409 | 14,875 | 28,506 | — | — | — | — |
| Static | 4,320 | 7,625 | 15,264 | 32,228 | 0,071 | 51,667 | 6,667 | 5,833 |
| EqualFactors | 4,426 | 7,982 | 16,371 | 31,814 | 0,067 | 53,333 | 5,833 | 7,917 |
| Dynamic | 4,072 | 6,930 | 15,547 | 30,109 | 0,068 | 50,417 | 5,833 | 8,333 |
| CFOBlend | 4,925 | 8,700 | 15,504 | 31,443 | 0,033 | 51,667 | 5,833 | 5,417 |
52 coortes a 3/6/12M, 48 a 24M. Coortes anuais (13, sem sobreposição, 12M): Static 16,137; EqualFactors 17,358; Dynamic 16,022; CFOBlend 18,559; SPY 15,631; universo 15,776; QQQ 21,761. Sobreposição média Static/Dynamic de 4,212 das 5 ações.

### Retornos médios brutos Top5 no trimestre seguinte por regime inicial
| Regime | N | SPY | Static | Dynamic | CFOBlend |
|---|---:|---:|---:|---:|---:|
| Bull | 33 | 2,946 | 2,430 | 2,000 | 2,990 |
| Bear | 8 | 8,695 | 10,842 | 11,330 | 13,125 |
| Sideways | 11 | 2,962 | 5,245 | 5,009 | 4,767 |
| Recovery | 0 | — | — | — | — |

**Decisão:** Dynamic não melhora consistentemente o Static; com 5 ações perde 1,02 pp de CAGR e Sharpe 0,06, com 10 ganha 1,00 pp mas DD pior. Regime Recovery não foi testável. CFOBlend 18,64% supera SPY nos 3 subperíodos mas não em 2026 (+0,41% vs +8,01%), e cai a 15,28% com 10 ações. O resultado anterior de 16,82% é de universo próprio por fator, não diretamente comparável; exigir dados completos para todos altera seleções. Não otimizar o filtro de completude pelo resultado. Nenhum modelo supera QQQ em 2013–25. Amostra muito reduzida, survivor/availability bias, SIC contemporâneo, dados de identidade e restatements não integralmente auditados; períodos reutilizados, múltiplos testes e pesos pré-propostos mas não verdadeiramente OOS. Retornos preditivos sobrepostos e sem custos; não há prova de significância estatística. Próximo: Portfolio Optimization (5/10/15 posições; equal vs inverse-vol e limites de concentração, frequência e buffers de ranking), manter Ensemble Strategy pendente. Antes de escolher configuração para implementação real, ampliar universo histórico e reservar teste independente.

## Experiência — Portfolio Optimization (v7, 2026-12-10)

### Protocolo replicável
- Mesma amostra de 34 ações, SEC companyfacts, Yahoo Chart preços ajustados, membership_intervals.parquet e no_trade_days.csv do Johnbrick123/sp500-data, classificações SIC atuais FF5/FF12. 167 avaliações mensais de janeiro de 2013 a novembro de 2026, 15–27 elegíveis, média 21,75. Exigir todas as seis métricas da v6 e volatilidade histórica de 63 retornos diários, anualizada por sqrt(252), com piso de 5%. Fórmulas, datas de publicação, normalização e regras de elegibilidade iguais à v6; calcular no fecho anterior ao primeiro dia de negociação do mês. Não confundir amostra independente das grandes tecnológicas com teste temporal independente.
- Quatro seletores fixos: CFOBlend = 0,7 percentil CFO Growth TTM + 0,3 percentil momentum 12-1; CFOGrowth = percentil CFO Growth TTM; Profitability = híbrido global/FF5; EqualFactors = média de Q/C/G/M (componentes v6). Ranking decrescente com ticker alfabético em empate. Score em [0,1].
- PO1: top N, pesos 1/N. PO2: top N, peso bruto max(0,01, score), normalizar. PO3: top N, peso bruto 1/vol63; PO4: top N, peso bruto max(0,01, score)/vol63; normalizar. PO5: percorrer ranking e admitir apenas até floor(0,4*N) posições de cada grupo FF5 (mínimo 1), selecionar até N; pesos iguais 1/N, preencher menos posições se necessário e deixar capital correspondente em caixa. Para N=5, máximo 2 por grupo, 20% por ação e 40% por grupo no rebalanceamento. Não é limite contínuo entre rebalanceamentos; PO5 altera a seleção, não apenas os pesos. PO6: primeiro manter atuais posições elegíveis que permaneçam no top N+5, por ordem de score; preencher restantes lugares pelo ranking; pesos iguais 1/N (ainda rebalanceia os pesos). Para N=5, buffer top10; N=10 top15; N=15 top20.
- Rebalancear ao fecho da primeira sessão de cada mês, trimestre (Jan/Abr/Jul/Out), semestre (Jan/Jul) ou ano (Jan), após sinais anteriores. Testar N=5 com quatro frequências, N=10/15 trimestral: 4 seletores * 6 regras * (4+2) = 144 configurações. Capital inicial 10.000 USD, posições fracionárias long-only, sem alavancagem, sem juros em caixa. Mesmo simulador v6: alvo = capital disponível * peso; custo = 0,001 * soma de |alvo - posição atual| antes de redimensionar; redimensionar alvos proporcionalmente após custo; não renormalizar slots em falta; manter posições não negociáveis e vender saídas do índice no primeiro fecho negociável, com custo. Custos de saída forçada excluídos do turnover reportado. Métricas: CAGR por dias/365,25; drawdown diário; Sharpe diário rf=0, sqrt(252); turnover anualizado soma de compras+vendas sobre valor da carteira. Sem impostos, FX ou slippage adicional. ETFs buy-and-hold com custo inicial. Sem cotações em falta nas posições dos resultados principais. Limites observados em datas de rebalanceamento.

### 5 ações, trimestral, 2013–2025
| Seletor | PO1 | PO2 | PO3 | PO4 | PO5 | PO6 |
|---|---:|---:|---:|---:|---:|---:|
| CFOBlend | 18,64 | 18,58 | 17,79 | 17,62 | 17,89 | 16,67 |
| Profitability | 16,57 | 16,67 | 16,53 | 16,65 | 15,14 | 13,02 |
| EqualFactors | 16,36 | 16,42 | 14,95 | 15,03 | 14,68 | 17,35 |
| CFOGrowth | 16,95 | 17,00 | 15,43 | 15,41 | 19,05 | 14,15 |
CAGR (%); SPY 14,55 (58.420,54 USD, DD -33,72%, Sharpe 0,89); QQQ 19,56 (101.880,22 USD, DD -35,12%, Sharpe 0,96); universo equiponderado 14,50 (58.107,84 USD, DD -35,88%, Sharpe 0,88).

### CAGR por frequência (mensal / trimestral / semestral / anual), N=5
| Seletor | PO1 | PO2 | PO3 | PO4 | PO5 | PO6 |
|---|---|---|---|---|---|---|
| CFOBlend | 15,41/18,64/20,23/16,41 | 15,55/18,58/20,13/16,53 | 14,70/17,79/18,84/16,40 | 14,85/17,62/18,69/16,48 | 17,72/17,89/20,30/17,70 | 16,64/16,67/17,65/16,51 |
| Profitability | 16,54/16,57/14,13/14,44 | 16,58/16,67/14,40/14,63 | 16,67/16,53/13,98/14,35 | 16,70/16,65/14,19/14,48 | 14,85/15,14/14,32/14,73 | 14,19/13,02/13,40/15,04 |
| EqualFactors | 14,34/16,36/15,63/15,84 | 14,33/16,42/15,71/15,88 | 13,90/14,95/14,56/16,43 | 14,08/15,03/14,59/16,52 | 15,00/14,68/13,76/14,14 | 15,48/17,35/14,80/12,91 |
| CFOGrowth | 17,64/16,95/18,40/17,18 | 17,69/17,00/18,39/17,02 | 17,32/15,43/16,69/16,81 | 17,31/15,41/16,75/16,75 | 18,79/19,05/20,49/16,66 | 15,00/14,15/16,37/16,84 |

### Sensibilidade ao número de posições, trimestral — CAGR N=10 / N=15
| Seletor | PO1 | PO2 | PO3 | PO4 | PO5 | PO6 |
|---|---|---|---|---|---|---|
| CFOBlend | 15,28/12,78 | 15,88/14,25 | 14,27/12,23 | 14,76/13,32 | 15,56/13,34 | 13,81/13,58 |
| Profitability | 12,09/14,35 | 12,68/13,68 | 12,68/13,43 | 13,30/13,33 | 13,40/14,65 | 14,63/14,21 |
| EqualFactors | 14,86/14,40 | 14,91/14,50 | 14,27/14,22 | 14,28/14,16 | 15,20/14,48 | 13,98/14,16 |
| CFOGrowth | 16,39/12,89 | 16,47/14,37 | 15,32/11,62 | 15,38/13,11 | 16,88/13,45 | 14,64/12,79 |

### Configurações de interesse e controles (período completo, subperíodos e 2026)
| Seletor / PO / N / meses | Capital final | CAGR | DD | Sharpe | Turnover | 2013–16 CAGR | 2017–20 CAGR | 2021–25 CAGR | Jan–nov 2026 retorno |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CFOGrowth/PO5/5/6 | 112633,91 | 20,49 | -31,73 | 1,05 | 2,18 | 14,91 | 24,67 | 21,97 | -6,02 |
| CFOBlend/PO5/5/6 | 110369,56 | 20,30 | -30,21 | 1,04 | 2,24 | 14,99 | 20,37 | 24,61 | -3,77 |
| CFOBlend/PO1/5/6 | 109526,68 | 20,23 | -35,28 | 1,04 | 2,22 | 17,21 | 22,67 | 20,82 | -3,77 |
| CFOBlend/PO2/5/6 | 108348,14 | 20,13 | -35,64 | 1,03 | 2,20 | 16,05 | 23,73 | 20,71 | -5,24 |
| CFOGrowth/PO5/5/3 | 96426,59 | 19,05 | -27,51 | 0,97 | 3,33 | 18,04 | 22,14 | 17,62 | -2,24 |
| CFOBlend/PO1/5/3 | 92209,99 | 18,64 | -28,86 | 0,97 | 3,25 | 18,88 | 22,38 | 15,60 | +0,41 |
| CFOGrowth/PO5/10/3 | 75918,59 | 16,88 | -27,44 | 0,96 | 2,20 | 17,25 | 23,79 | 11,50 | -4,82 |
| EqualFactors/PO6/5/3 | 79954,41 | 17,35 | -35,15 | 0,90 | 1,21 | 15,27 | 19,32 | 16,96 | +0,34 |
| Profitability/PO1/5/3 | 73358,36 | 16,57 | -32,59 | 0,93 | 0,92 | 9,86 | 21,63 | 18,55 | +7,07 |
| CFOGrowth/PO1/10/3 | 71861,57 | 16,39 | -27,44 | 0,95 | 2,22 | 15,86 | 23,00 | 11,83 | -2,16 |
| CFOBlend/PO6/5/3 | 74137,77 | 16,67 | -33,27 | 0,88 | 1,90 | 14,69 | 21,54 | 12,14 | -4,75 |
| SPY | 58420,54 | 14,55 | -33,72 | 0,89 | 0,08 | 13,50 | 15,67 | 14,66 | +8,01 |
| QQQ | 101880,22 | 19,56 | -35,12 | 0,96 | 0,08 | 16,63 | 28,32 | 15,42 | +7,60 |
Subperíodos reiniciados com 10k. 2026 não anualizado. Candidatos escolhidos retrospectivamente pelo resultado completo, não holdout.

### Custos (CAGR a 0 / 0,10 / 0,25 / 0,50% por execução)
- CFOGrowth/PO5/5/6: 20,75 / 20,49 / 20,09 / 19,43.
- CFOBlend/PO5/5/6: 20,57 / 20,30 / 19,89 / 19,22.
- CFOBlend/PO1/5/6: 20,49 / 20,23 / 19,83 / 19,16.
- CFOBlend/PO2/5/6: 20,39 / 20,13 / 19,73 / 19,07.
- CFOGrowth/PO5/5/3: 19,45 / 19,05 / 18,46 / 17,47.
- CFOBlend/PO1/5/3: 19,03 / 18,64 / 18,07 / 17,11.
- EqualFactors/PO6/5/3: 17,49 / 17,35 / 17,14 / 16,78.

### Sensibilidade adicional ao calendário (N=5)
Investimento inicial no primeiro fecho de janeiro de 2013 em todos os casos; rebalancear daí em diante no par de meses indicado. A primeira fase para os pares alternativos é, portanto, um período inicial inferior a 6 meses. Mesma data final.
| Meses | CFOGrowth PO5 CAGR / DD | CFOBlend PO5 CAGR / DD | CFOBlend PO1 CAGR / DD |
|---|---|---|---|
| Jan/Jul | 20,49/-31,73 | 20,30/-30,21 | 20,23/-35,28 |
| Fev/Ago | 17,95/-33,24 | 17,06/-30,34 | 17,44/-30,31 |
| Mar/Set | 15,02/-35,32 | 15,13/-33,94 | 16,48/-33,94 |
| Abr/Out | 13,80/-33,65 | 12,06/-36,78 | 13,02/-36,78 |
| Mai/Nov | 16,91/-27,73 | 17,45/-32,55 | 14,34/-34,92 |
| Jun/Dez | 18,21/-36,16 | 16,54/-38,79 | 14,37/-41,53 |
Nenhuma fase alternativa supera QQQ. Média aritmética dos CAGR de CFOGrowth PO5 17,06%; CFOBlend PO5 16,42% (não retorno de uma carteira). CFOGrowth PO5 supera SPY em 5/6 fases e CFOBlend PO5 5/6. Com 0,50% por execução os 4 candidatos semestrais ficam abaixo do CAGR de QQQ a custo base.

**Decisão:** semestral Jan/Jul supera QQQ em quatro configurações exploratórias, mas a vantagem é frágil a alterações de calendário e concentração; todos os quatro perderam dinheiro em jan–nov 2026. Não há demonstração de vantagem robusta. PO5 com CFOGrowth é candidato a replicação (trimestral 19,05%, semestral 20,49%, limites FF5 aplicados em rebalanceamentos). PO6 reduz turnover mas não melhora universalmente: EqualFactors 16,36→17,35%, turnover 2,63→1,21 e DD -28,30→-35,15%; CFOBlend 18,64→16,67%, turnover 3,25→1,90. Inverse-vol não é otimização de covariância/risk parity e não trouxe melhoria de CAGR nos quatro seletores no teste trimestral. Continuam limitações v6: amostra pequena, forte concentração, disponibilidade e sobrevivência, classificações setoriais atuais, várias hipóteses reutilizam mesmos dados, sem verdadeira validação independente nem significância formal, custos aproximados e sem impostos/FX. Não foram efetuadas ordens. Próximo teste: Ensemble Strategy, comparar combinação simples e diversificação entre modelos/sinais e estratégias sem otimizar pesos no conjunto completo; preservar controles fixos e reservar validação independente antes de implementar dinheiro real.

## Experiência — Ensemble Strategy (v8, 2026-12-10)

### Protocolo replicável
- Exatamente o universo e as métricas da v7, incluindo os seis indicadores completos e volatilidade de 63 sessões, mesmo quando não utilizados diretamente pelo seletor; 34 empresas, 15–27 elegíveis (média 21,75), 167 sinais mensais. SEC Company Facts, Yahoo Chart preços ajustados, composição histórica e suspensões de Johnbrick123/sp500-data, classificações SIC atuais FF5/FF12. Sem alterações aos critérios em função do resultado. Datas de sinal no fecho anterior ao primeiro dia de negociação mensal, execução no fecho seguinte. Capital inicial 10.000 USD, long-only fracionário, sem juros em caixa, impostos ou câmbio. Custo base 0,10% da soma dos montantes de compra/venda antes do redimensionamento proporcional dos alvos para suportar custos, como v7. Saídas do índice liquidadas no primeiro fecho negociável, com custo; posições temporariamente não negociáveis mantidas ao último preço. Nenhuma cotação em falta nas posições dos resultados apresentados. Turnover v8 inclui saídas forçadas e usa NAV de fim do dia como denominador (difere ligeiramente de v7). Sharpe diário rf=0, anualizado sqrt(252), drawdown diário, CAGR por dias/365,25.
- Seletores fixos, conforme v7: CFOGrowth, CFOBlend (70% CFOGrowth + 30% momentum 12-1), Profitability híbrido, EqualFactors (25% cada Q/C/G/M). Percentis ascendentes com empates pelo rank médio, de 0 a 1; para seleção, empates resolvidos por ticker alfabético. A amostra e os seletores foram escolhidos com base em investigação anterior; não são independentes estatisticamente nem constituem holdout.
- E1 Score Ensemble: recalcular percentil global do score de cada um dos 4 seletores no universo elegível comum, tirar a média aritmética dos quatro percentis; selecionar top N; peso 1/N. E2 Consensus: cada seletor vota em seu top N de percentil (empate por ticker); score = votos + 0,5 * média dos quatro percentis; selecionar top N por ordem decrescente. E1/E2 principais N=5, PO1, frequência 3 ou 6 meses, Jan/Abr/Jul/Out ou Jan/Jul. Sensibilidade N=5/10 PO5 trimestral/semestral e N=10 PO1 trimestral; PO5 máximo floor(0,4*N) posições FF5 por grupo, mínimo 1, posições vazias ficam em caixa. Votos calculados antes de aplicar limite setorial.
- E3 Portfolio Ensemble: quatro subcarteiras autónomas, 25% do capital inicial cada, sem transferências nem equalização de NAV entre subcarteiras: CFOGrowth PO5 N=5 Jan/Jul; CFOBlend PO1 N=5 Jan/Abr/Jul/Out; Profitability híbrido PO1 N=5 Jan/Abr/Jul/Out; EqualFactors PO6 N=5 Jan/Abr/Jul/Out (buffer top10, peso igual). Agregar diariamente NAV e posições pelo ticker; taxas cobradas separadamente por subcarteira, sem netting. Pesos das subcarteiras podem derivar; exposição consolidada não é limitada pelo limite individual de cada subcarteira.
- E4 Temporal Ensemble: seis subcarteiras autónomas CFOGrowth PO5 N=5, cada uma com 1/6 inicial, Jan/Jul, Fev/Ago, Mar/Set, Abr/Out, Mai/Nov, Jun/Dez. Todas entram no primeiro fecho de janeiro, depois cada uma segue seu calendário (primeiro intervalo das fases alternativas inferior a 6M). Sem reequilibrar entre subcarteiras. E4_Blend troca apenas seletor por CFOBlend. E4_Staggered: mesmo CFOGrowth, mas cada subcarteira fica em caixa até ao primeiro mês do seu calendário, incluindo em cada subperíodo reiniciado. E34: 50% E3 + 50% E4 iniciais, sem transferência entre partes. Retornos calculados do NAV agregado, não média de CAGR, Sharpe ou drawdown. Medidas de concentração: média diária do número de tickers distintos, maior peso individual e maior peso de grupo FF5, não limites contínuos. QQQ/SPY são ETFs de referência com compra inicial e custo de 0,1%, preços ajustados.

### Resultados completos, 2013–2025
| Modelo | NAV USD | CAGR % | DD % | Sharpe | Turnover anual | N médio diário | Maior peso médio % | Maior grupo médio % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SPY | 58420,54 | 14,55 | -33,72 | 0,89 | 0,08 | 1 | — | — |
| QQQ | 101880,20 | 19,56 | -35,12 | 0,96 | 0,08 | 1 | — | — |
| Universe | 58107,84 | 14,50 | -35,88 | 0,88 | 0,58 | 21,46 | 5,75 | 37,23 |
| CFOGrowth PO5 6M | 112633,89 | 20,49 | -31,73 | 1,05 | 2,19 | 5 | 22,32 | 41,09 |
| CFOBlend PO5 6M | 110369,53 | 20,30 | -30,21 | 1,04 | 2,25 | 5 | 22,25 | 40,60 |
| CFOBlend PO1 3M | 92210,02 | 18,64 | -28,86 | 0,97 | 3,25 | 5 | 21,75 | 46,00 |
| Profitability PO1 3M | 73358,37 | 16,57 | -32,59 | 0,93 | 0,92 | 5 | 21,60 | 48,24 |
| Multifactor PO6 3M | 79954,39 | 17,35 | -35,15 | 0,90 | 1,21 | 5 | 21,76 | 43,68 |
| E1 3M | 74284,45 | 16,69 | -32,83 | 0,91 | 2,85 | 5 | 21,69 | 45,86 |
| E2 3M | 73381,88 | 16,58 | -27,15 | 0,89 | 3,12 | 5 | 21,70 | 44,98 |
| E1 6M | 78311,70 | 17,16 | -28,86 | 0,97 | 1,96 | 5 | 22,09 | 45,38 |
| E2 6M | 88127,76 | 18,23 | -32,57 | 0,98 | 2,03 | 5 | 22,17 | 47,34 |
| E3 | 89539,17 | 18,38 | -29,97 | 1,02 | 1,97 | 10,08 | 19,50 | 38,32 |
| E4 | 79569,05 | 17,31 | -30,96 | 0,94 | 2,36 | 8,39 | 21,01 | 37,54 |
| E4_Blend | 74677,26 | 16,73 | -32,08 | 0,91 | 2,29 | 8,76 | 20,70 | 36,37 |
| E4_Staggered | 75673,91 | 16,85 | -30,93 | 0,92 | 2,31 | 8,39 | 20,69 | 36,96 |
| E34 | 84554,11 | 17,86 | -29,78 | 0,99 | 2,16 | 11,48 | 19,25 | 37,04 |
| E1 PO5 5 3M | 74821,61 | 16,75 | -30,66 | 0,90 | 2,79 | 5 | 21,70 | 39,95 |
| E1 PO5 5 6M | 78164,72 | 17,15 | -30,66 | 0,95 | 1,91 | 5 | 22,10 | 39,58 |
| E1 PO5 10 3M | 67851,51 | 15,88 | -34,92 | 0,93 | 1,88 | 10 | 11,25 | 35,89 |
| E1 PO5 10 6M | 56409,47 | 14,24 | -34,92 | 0,86 | 1,34 | 10 | 11,52 | 35,92 |
| E1 PO1 10 3M | 69250,28 | 16,06 | -34,92 | 0,94 | 1,77 | 10 | 11,27 | 38,85 |
| E2 PO5 5 3M | 70951,87 | 16,28 | -30,66 | 0,87 | 3,09 | 5 | 21,62 | 39,14 |
| E2 PO5 5 6M | 85275,74 | 17,93 | -32,57 | 0,96 | 2,07 | 5 | 22,02 | 40,22 |
| E2 PO5 10 3M | 70527,33 | 16,22 | -31,73 | 0,95 | 1,94 | 10 | 11,27 | 35,69 |
| E2 PO5 10 6M | 57954,84 | 14,48 | -31,73 | 0,88 | 1,42 | 10 | 11,56 | 36,11 |
| E2 PO1 10 3M | 71535,63 | 16,35 | -31,73 | 0,96 | 1,80 | 10 | 11,29 | 38,66 |

### Subperíodos (reiniciados, CAGR nos três primeiros e retorno acumulado jan–nov 2026)
| Modelo | 2013–16 | 2017–20 | 2021–25 | 2026 |
|---|---:|---:|---:|---:|
| SPY | 13,50 | 15,67 | 14,66 | 8,01 |
| QQQ | 16,63 | 28,32 | 15,42 | 7,60 |
| Universe | 14,09 | 18,18 | 12,02 | -0,02 |
| CFOGrowth PO5 6M | 14,91 | 24,67 | 21,97 | -6,02 |
| CFOBlend PO5 6M | 14,99 | 20,37 | 24,61 | -3,77 |
| CFOBlend PO1 3M | 18,88 | 22,38 | 15,60 | 0,41 |
| Profitability PO1 3M | 9,86 | 21,63 | 18,55 | 7,07 |
| Multifactor PO6 3M | 15,27 | 19,32 | 16,96 | 0,34 |
| E1 3M | 16,40 | 19,37 | 15,05 | -7,69 |
| E2 3M | 13,38 | 17,26 | 18,89 | 9,79 |
| E1 6M | 14,81 | 23,96 | 13,98 | -1,51 |
| E2 6M | 13,30 | 21,32 | 19,97 | -3,23 |
| E3 | 14,87 | 22,04 | 18,37 | 0,45 |
| E4 | 12,76 | 24,00 | 17,39 | -4,90 |
| E4_Blend | 10,53 | 23,05 | 17,69 | -4,31 |
| E4_Staggered | 11,22 | 22,23 | 14,94 | 3,96 |
| E34 | 13,83 | 23,03 | 17,88 | -2,23 |

### CAGR por custos 0 / 0,10 / 0,25 / 0,50%
| Modelo | 0 | 0,10 | 0,25 | 0,50 |
|---|---:|---:|---:|---:|
| E1 3M | 17,02 | 16,69 | 16,19 | 15,36 |
| E1 6M | 17,39 | 17,16 | 16,82 | 16,24 |
| E2 3M | 16,94 | 16,58 | 16,03 | 15,13 |
| E2 6M | 18,47 | 18,23 | 17,87 | 17,27 |
| E3 | 18,61 | 18,38 | 18,03 | 17,45 |
| E4 | 17,58 | 17,31 | 16,89 | 16,21 |
| E4_Blend | 17,00 | 16,73 | 16,33 | 15,66 |
| E4_Staggered | 17,12 | 16,85 | 16,45 | 15,78 |
| E34 | 18,11 | 17,86 | 17,48 | 16,85 |

### Predição Top5 por coortes trimestrais (retornos brutos, 52 coortes 3/6/12M e 48 a 24M)
| Modelo | 3M | 6M | 12M | 24M | IC 24M | Supera SPY 24M | Duplica 24M | Perda >=30% 24M |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SPY | 3,834 | 7,291 | 15,130 | 30,484 | — | — | — | — |
| QQQ | 5,105 | 10,058 | 21,301 | 44,441 | — | — | — | — |
| Universe | 3,906 | 7,409 | 14,875 | 28,506 | — | — | — | — |
| E1 | 4,526 | 8,190 | 15,777 | 32,993 | 0,059 | 53,333 | 6,250 | 5,417 |
| E2 | 4,472 | 8,545 | 15,747 | 32,703 | 0,062 | 52,500 | 7,083 | 6,250 |
| CFOBlend | 4,925 | 8,700 | 15,504 | 31,443 | 0,033 | 51,667 | 5,833 | 5,417 |
| CFOGrowth | 4,574 | 8,515 | 17,006 | 32,208 | 0,061 | 53,750 | 5,833 | 7,083 |
| Profitability | 4,387 | 7,537 | 14,699 | 31,531 | 0,056 | 48,750 | 6,667 | 5,000 |
| EqualFactors | 4,426 | 7,982 | 16,371 | 31,814 | 0,066 | 53,333 | 5,833 | 7,917 |
Nota: IC Spearman médio por coorte; horizontes sobrepostos; não significância formal.

### Correlação mensal entre subcarteiras E3 (156 meses)
| | CFOGrowth | CFOBlend | Profitability | Multifactor |
|---|---:|---:|---:|---:|
| CFOGrowth | 1 | 0,838 | 0,768 | 0,797 |
| CFOBlend | 0,838 | 1 | 0,762 | 0,828 |
| Profitability | 0,768 | 0,762 | 1 | 0,792 |
| Multifactor | 0,797 | 0,828 | 0,792 | 1 |

### Retornos anuais contínuos, não reiniciados (%)
| Ano | SPY | QQQ | CFOGrowth PO5 6M | E3 | E4 | E2 3M |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2013 | 28,872 | 32,293 | 19,109 | 36,703 | 26,335 | 40,531 |
| 2014 | 13,464 | 19,181 | 13,223 | 10,078 | 3,721 | 7,345 |
| 2015 | 1,234 | 9,436 | 24,079 | 14,200 | 14,980 | 3,544 |
| 2016 | 11,998 | 7,098 | 4,087 | 1,186 | 7,181 | 5,697 |
| 2017 | 21,705 | 32,664 | 27,000 | 26,225 | 25,304 | 18,747 |
| 2018 | -4,569 | -0,126 | 0,570 | 2,489 | 5,091 | -10,974 |
| 2019 | 31,224 | 38,962 | 36,819 | 38,071 | 37,655 | 41,513 |
| 2020 | 18,332 | 48,406 | 40,301 | 26,567 | 31,747 | 28,013 |
| 2021 | 28,729 | 27,420 | 45,943 | 37,073 | 35,771 | 41,547 |
| 2022 | -18,175 | -32,577 | -25,178 | -18,334 | -23,499 | -16,901 |
| 2023 | 26,176 | 54,856 | 20,450 | 16,608 | 16,396 | 11,250 |
| 2024 | 24,886 | 25,578 | 23,272 | 22,310 | 18,890 | 17,005 |
| 2025 | 17,719 | 20,773 | 62,683 | 42,664 | 43,546 | 51,587 |

**Decisão:** E3 é o ensemble principal com maior CAGR e Sharpe (18,38%, 1,02) e menor DD que SPY e QQQ; bate SPY nos 3 subperíodos reiniciados, em 8/13 anos contínuos, mas não em 2026 (+0,45% vs +8,01%). As quatro subcarteiras têm correlações mensais altas (0,762–0,838), logo não são fontes de alpha independentes. E4 reduz escolha retrospetiva de fase, mas 17,31% vs 20,49% da fase Jan/Jul; entrada verdadeiramente escalonada 16,85%; E3+E4 17,86%. E2 3M superou ambos os índices em 2026 (+9,79%), mas não no CAGR completo vs QQQ. E1/E2 melhoram modestamente o retorno preditivo de 24M face ao universo, com IC fraco e taxa de sucesso perto de 50%. Nenhuma variante Ensemble superou QQQ no período completo; duas sensibilidades N=10 PO5 6M ficaram abaixo de SPY. Resultados exploratórios; múltiplos testes retrospetivos, universo fixo e pequeno, survivor/availability bias, dados atuais de SIC, identidades e filings não integralmente auditados; sem significância estatística. Não houve execução de ordens. Próximo passo prioritário: congelar regras dos poucos candidatos, ampliar para universo histórico com deslistadas e identificadores point-in-time, replicar num universo não estudado (ex.: outras empresas históricas S&P500, incluindo entrantes), com holdout temporal reservado e avaliação de custos/impostos, exposição e benchmark. Não otimizar mais pesos/datas na mesma amostra. Só então decidir sobre implementação e paper trading. Backlog: oito experiências concluídas em caráter exploratório; validação independente ainda pendente.
