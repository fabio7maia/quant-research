# Auditoria quantitativa independente: relatório final

Datas dos dados: até 2026-12-09. Protocolo congelado: v3. Gerado por `python -m validation.final_report`
a partir de agregados versionados em `results/independent-audit/`. Não é aconselhamento de investimento,
não valida nenhuma estratégia e não autoriza ordens.

## 1. Resumo executivo

**O que se fez.** Havia 11 regras de seleção de ações (S01 a S11) com resultados muito bons reportados para
2013-2025. Reconstruímos os dados a partir de fontes públicas, tentámos refazer os resultados e depois
testámos as mesmas regras de forma mais exigente: com as empresas que estavam no S&P 500 em cada data
(incluindo as que depois saíram ou desapareceram), usando apenas informação já publicada nessa data.

**O que se encontrou.**

- **Os números originais podem, quase todos, ser refeitos.** {{count.reproduced}} das 11 regras dão
  praticamente o mesmo resultado. A S09 não. Refazer um número significa que ele decorre das regras escritas
  e de dados públicos; não significa que a regra funcione.
- **Os números originais assentam em 34 empresas que sobreviveram** até hoje: as que faliram ou foram
  compradas ficaram de fora. Ao passar para o universo completo, a escolha das empresas retira entre
  {{selection.min}} e {{selection.max}} pontos de rendimento anual às regras (exceto S09).
- **No teste corrigido, {{count.above_SPY}} das 11 regras rendem mais do que o S&P 500 (SPY) e
  {{count.above_QQQ}} mais do que o Nasdaq-100 (QQQ).** Contra a alternativa mais simples, comprar em partes
  iguais todas as empresas avaliáveis, {{count.below_ew}} ficam iguais ou abaixo.
- **Nenhuma regra passa os testes estatísticos** que descontam o facto de se terem experimentado muitas
  combinações. Isto não prova que não exista efeito: com este historial não se consegue distinguir
  habilidade de sorte.
- **Quedas grandes.** Várias regras perderam cerca de metade do valor a certa altura, contra cerca de um
  terço do SPY.

**Conclusão.** Sob as regras congeladas: {{count.refuted}} regras refutadas na versão corrigida,
{{count.inconclusive}} inconclusivas, {{count.supported}} suportadas. **Nenhuma está validada e nenhuma deve
ser usada com dinheiro.** A única que ainda justifica ser observada com dados futuros é a {{list.keep}} (no
universo completo {{S02.excess}} pontos por ano acima dos pesos iguais), com reservas fortes: o intervalo de
incerteza inclui zero, quase todo o excesso desaparece sem cinco ações (fica {{s02.top5}} pontos) e o ano de
2026 depende de uma única ação.

**O que fazer.** Observar apenas: {{list.keep}}. Repensar: {{list.improve}}. Abandonar: {{list.abandon}}. Não
integrar nenhuma como sinal.

{{table:verdicts}}

## 2. Como ler este relatório

- **CAGR**: rendimento anual composto. **Queda máxima**: maior perda desde um pico. **Sharpe**: rendimento
  por unidade de oscilação. **pp**: pontos percentuais.
- **Original reproduzido** (motor "legacy"): as regras como foram escritas, com as suas aproximações.
- **Corrigido**: as mesmas fórmulas com informação datada pela aceitação na SEC, sem espreitar o dia de
  execução, com setor histórico, custos exatos e saídas de empresas tratadas.
- **Universos**: U34 (as 34 originais), U150 (amostra por hash), U_PIT (S&P 500 em cada data, o principal),
  U_UNSEEN (U_PIT sem os nomes já usados em testes fundamentais; os preços já tinham sido vistos), U_SEEN
  (o complemento).
- **Nenhum período é um holdout.** 2013-2025 e janeiro a novembro de 2026 já tinham sido estudados. Só os
  dias de dezembro de 2026 são novos e não permitem concluir nada.
- Todos os resultados incluem uma comissão de {{fee_pct}}% sobre o valor transacionado; não incluem
  impostos, câmbio, spreads de mercado nem impacto no preço.
- As siglas F01 a F27 são os problemas encontrados (secção 3 e [AUDIT_FINDINGS.md](AUDIT_FINDINGS.md)).

## 3. Problemas encontrados e o que foi corrigido

P0 invalida ou infla materialmente a conclusão principal; P1 viés material ou bloqueio de uma entrega; P2
correção ou completude de efeito limitado ou desconhecido; P3 higiene. "Corrigido" refere-se ao motor ou ao
código desta auditoria: **o desenho original continua a ter o problema**.

| ID | Sev. | Problema | Estado |
|---|---|---|---|
| F01 | P0 | As 34 empresas são sobreviventes | Corrigido no universo U_PIT; medido |
| F02 | P0 | As regras de destaque são as melhores de muitas tentativas, sem correção | Medido (Reality Check, SPA, Holm, DSR); não corrigível retroativamente |
| F03 | P1 | Usa documentos entregues no próprio dia do sinal | Corrigido no motor corrigido |
| F04 | P1 | A seleção olha para o dia de execução | Corrigido no motor corrigido |
| F05 | P1 | Setor atual (SIC) aplicado a todo o passado | Corrigido no motor corrigido |
| F06 | P1 | Não havia registo mestre de títulos | Corrigido; ficam nomes por identificar |
| F07 | P1 | Nenhuma regra tinha sido corrida com dados reais neste código | Fechado |
| F08 | P1 | Datas fixas no código | Corrigido nos caminhos desta auditoria; restos na bateria antiga e em `backtesting.run` |
| F09 | P1 | S09 não estava implementada | Implementada; não reproduzida |
| F10 | P1 | Normalização escrevia todos os factos SEC para disco | Corrigido |
| F11 | P2 | Cálculo de fatores não escalava | Corrigido |
| F12 | P2 | Elegibilidade da S08 diferente | Resolvido pelo protocolo v2; sem efeito |
| F13 | P2 | Faltavam PO2, PO3 e PO4 | Corrigido; checkpoints reproduzidos |
| F14 | P2 | Bateria de robustez estreita | Corrigido |
| F15 | P2 | Protocolo independente abortava e só testava S01-S05 | Corrigido em `validation/inference_run.py`; `validation/independent.py` não foi reescrito |
| F16 | P2 | Sem CI; os testes Python só correm à mão | **Em aberto** |
| F17 | P2 | Cisões (spin-offs) podem estar mal ajustadas nos preços | **Em aberto**: não se sabe que fonte está certa |
| F18 | P2 | Uma etiqueta de menor prioridade substitui a principal | Quantificado; regra mantida |
| F19 | P2 | Cálculo aproximado da comissão | Corrigido no motor corrigido; efeito desprezável |
| F20 | P2 | Preço ajustado usado como preço de execução | **Não corrigido** (aproximação documentada) |
| F21 | P2 | Saídas sem cotação ignoradas | Corrigido no motor corrigido |
| F22 | P1 | Nenhum período limpo para teste | **Não corrigível**; só dados futuros |
| F23 | P3 | Convenção de duração inconsistente | Mantida; sem efeito |
| F24 | P3 | Catálogo de candidatos errado | Corrigido |
| F25 | P3 | As fontes mudam com o tempo | Mitigado com checksums |
| F26 | info | SPY e QQQ reproduzem o valor reportado | Confirmado |
| F27 | P2 | CFO lido de uma única etiqueta | Corrigido por alternativa no motor corrigido; limitação em {{cfo.discontinued}} de {{cfo.fallback_only}} períodos |

Outros avisos de dados: a subida de uma ação (MRNA) em 2026-08-19 só existe numa fonte de preços; o movimento
de DF em 2013-05-24 é suspeito; uma série (BBBY-202305) tem um buraco tratado como suspensão; a Viatris usa
para 2019-12 a 2020-11 contas de outro negócio. Nada foi removido nem alterado nos dados.

## 4. Dados e cobertura

- **Fontes**: SEC (company facts, submissions, Financial Statement Data Sets, lista de CIK), obtidas pelo
  utilizador com acesso identificado; sp500-data (preços e composição do índice); Yahoo (réplica original);
  biblioteca French (fatores e setores). Ver [DATA_SOURCES.md](../../DATA_SOURCES.md). Os dados em bruto
  ficam só na máquina local e não são redistribuídos.
- **Último dia**: 2026-12-09.
- **Universo**: {{labels}} etiquetas do S&P 500 desde 2013-01-02. Com identidade verificada:
  {{verified_sessions_pct}}% dos dias-membro; com preço: {{priced_sessions_pct}}%.
- **Cobertura no teste principal** (identidade, janela de preços e relatório anual anterior):
  {{coverage_pct}}% dos pares empresa-data em 2013-2025, acima do mínimo de 75%.
- **Elegibilidade é outra coisa**: só {{eligible_pct}}% dos pares são avaliáveis pelas regras (em média
  {{eligible_mean}} empresas por data), porque bancos, seguradoras e outras não reportam as rubricas exigidas.
  As conclusões aplicam-se à parte do índice que as regras conseguem avaliar.
- **Nada foi descartado em silêncio**: {{never_covered}} etiquetas nunca têm cobertura e {{never_eligible}}
  nunca são elegíveis; lista nome a nome em
  `results/independent-audit/coverage/dataset-v3/pit_coverage_by_name.csv`.
- **Reexpressões contabilísticas**: contadas em [DATA_COVERAGE.md](DATA_COVERAGE.md); o motor corrigido usa
  o valor conhecido em cada data.

Manifestos das fontes e respetivos checksums:

{{table:snapshots}}

## 5. Método

1. **Protocolo congelado** antes dos resultados (v1 e v2), e v3 antes de qualquer resultado no universo
   alargado, decidido só com dados de cobertura. Ver [PROTOCOL.md](PROTOCOL.md),
   [PROTOCOL-v2.md](PROTOCOL-v2.md), [PROTOCOL-v3.md](PROTOCOL-v3.md).
2. **Réplica** com o motor original (já existente no repositório, escrito para seguir o método original; não
   é uma segunda implementação feita de raiz).
3. **Decomposição** da diferença, uma alteração de cada vez.
4. **Avaliação corrigida** em cinco universos e todas as janelas.
5. **Robustez**: custos, número de posições, frequência e calendário, regimes, exclusão dos maiores
   contribuidores, 1000 carteiras aleatórias, bootstrap por blocos.
6. **Inferência**: 144 configurações, testes múltiplos, regressões de fatores, walk-forward.

Tolerâncias de reprodução: CAGR {{tol.cagr}} pp, queda máxima {{tol.mdd}} pp, Sharpe {{tol.sharpe}}, capital
final {{tol.nav}}%. "Reproduzida parcialmente": CAGR a menos de 1 pp, queda a menos de 3 pp e o mesmo sinal
contra SPY e QQQ.

## 6. Original contra reproduzido (2013-2025)

Cada célula é "reportado / reproduzido". {{parity.within}} linhas de controlo da réplica de S01-S08, S10, S11
e controlos ficam dentro da tolerância. A S09 falha por pouco o limite da reprodução parcial (diferença de
CAGR de {{s09.gap}} pp) e nada foi ajustado para o passar.

{{table:legacy}}

## 7. Porque o resultado corrigido é diferente

Pontos de CAGR em 2013-2025, passos acumulados. A S09 é comparada em U150 e as restantes em U_PIT.
**A repartição depende da ordem dos passos**, porque carteiras de cinco nomes não são aditivas; os intervalos
estão em [ATTRIBUTION.md](ATTRIBUTION.md).

{{table:attribution}}

## 8. Resultados atualizados (motor corrigido)

### 8.1 U_PIT, 2013-2025 (já estudado)

{{table:pit_r}}

### 8.2 U_PIT, contínuo 2013 a 2026-12-09

{{table:pit_c}}

### 8.3 Ano de 2026

Rendimento total do período, sem anualizar. Menos de um ano não é evidência. "Jan-nov" é a janela comparável
com o reportado; "reiniciado" recomeça o capital em janeiro; "contínuo" mantém as carteiras de 2025. Sem a
ação MRNA, o 2026 reiniciado da S02 passa de um ganho de {{s02.y26}}% para um CAGR de
{{s02.y26.no_mrna_cagr}}%.

{{table:recent}}

### 8.4 Por universo: CAGR % / queda máxima %, 2013-2025

{{table:universes_r}}

### 8.5 Por universo: CAGR % / queda máxima %, contínuo

{{table:universes_c}}

### 8.6 Subperíodos em U_PIT (CAGR %)

{{table:subperiods}}

### 8.7 Exposição setorial média em U_PIT (% do valor, grupos Fama-French 5)

{{table:sectors}}

Com 5 nomes, cada posição pesa cerca de um quinto da carteira. Com 20 posições, as 11 regras ficam entre
{{n20.min}}% e {{n20.max}}% de CAGR; com a regra original, as de cinco nomes ficam entre {{n5.min}}% e
{{n5.max}}%. Escolher agora outro número de posições seria ajustar aos resultados.

### 8.8 Último fecho: composições hipotéticas

**Só para investigação. Não é recomendação nem ordem.** Rankings completos em
`results/independent-audit/corrected/latest-2026-12-09.json`.

{{table:latest}}

## 9. Comparação com SPY, QQQ e pesos iguais

U_PIT, 2013-2025, diferença de CAGR em pp e intervalo de 95% (bootstrap emparelhado, blocos de 63 sessões,
sem correção para testes múltiplos). "Pesos iguais" é o controlo com o mesmo calendário.

{{table:benchmarks}}

Em U_PIT, {{count.above_ew}} regras têm CAGR acima dos pesos iguais, {{count.above_SPY}} acima do SPY e
{{count.above_QQQ}} acima do QQQ. Quando o intervalo inclui zero, o historial não permite afirmar diferença,
nem num sentido nem no outro.

## 10. Evidência estatística e os seus limites

{{table:statistics}}

- **Testes múltiplos**: o menor p bruto das 11 hipóteses principais é {{min_raw_p}}; o menor p de Holm é
  {{min_holm_p}}.
- **Busca de 144 configurações**: Reality Check e SPA nunca ficam abaixo de {{min_search_p}} (contra SPY e
  pesos iguais, nas 34 originais e em U_PIT). A busca real foi maior do que estas 144.
- **Escolher a melhor do passado**: escolhendo cada janeiro a melhor dos três anos anteriores obtém-se, em
  2016-2025, {{walk.u34}}% ao ano nas 34 (a melhor escolhida a posteriori: {{walk.u34.insample}}%; pesos
  iguais: {{walk.u34.ew}}%) e {{walk.pit}}% em U_PIT (a posteriori: {{walk.pit.insample}}%; pesos iguais:
  {{walk.pit.ew}}%).
- **Poder de ordenação**: a correlação trimestral média entre pontuação e retorno seguinte em U_PIT está
  entre {{ic.min}} e {{ic.max}} (maior |t|: {{ic.max_t}}).
- **Limites**: 13 coortes anuais e {{reg.months}} meses dão pouca potência estatística; "não significativo"
  não é "sem efeito". Os bootstraps supõem estacionaridade. Os resultados corrigidos já tinham sido vistos
  quando os testes de inferência foram escritos.
- **"Refutada"** é o rótulo da regra congelada: excesso não positivo e percentil aleatório abaixo de 75, ou
  limite superior do intervalo abaixo de metade do excesso reportado. Nas refutadas aplica-se o primeiro
  ramo, e **os seus intervalos ainda incluem valores positivos** contra os pesos iguais.

## 11. Veredito independente por estratégia

Valores em U_PIT, 2013-2025, salvo indicação. As listas "a favor" e "contra" são geradas dos agregados pelos
mesmos critérios para todas; a "leitura" é o juízo do auditor.

{{table:strategies}}

## 12. Manter, melhorar, abandonar

A decisão é uma regra simples **definida nesta fase, já conhecidos os resultados** (não faz parte do
protocolo congelado): abandonar se refutada ou se o excesso a {{relevance_fee_pct}}% de custo não chega a
2 pp por ano; manter em observação se, além disso, o percentil aleatório for pelo menos 95 e o excesso em
U_UNSEEN for positivo; melhorar nos restantes casos.

- **Manter (só observação, sem dinheiro):** {{list.keep}}.
- **Melhorar (nova formulação, novo congelamento, dados futuros):** {{list.improve}}.
- **Abandonar:** {{list.abandon}}. "Abandonar" significa deixar de investir trabalho nesta formulação, não
  que esteja provado que não há efeito.

A ficha para uma eventual observação futura está em
`results/independent-audit/frozen/prospective-v1.json`.

## 13. Hipóteses novas (NÃO TESTADAS)

Nenhuma foi testada. Várias nascem de observar estes mesmos dados, pelo que só dados futuros as podem testar;
testá-las no historial atual não seria evidência independente.

| ID | Hipótese (não testada) | Racional económico | Como testar |
|---|---|---|---|
| H1 | Os mesmos sinais com 20 a 30 posições têm um excesso mais estável do que com 5 | Menos risco específico de uma empresa; o sinal é fraco por ação | Congelar antes; observar a partir de 2027 |
| H2 | Pontuar dentro de cada setor, com métricas próprias para bancos e seguradoras | As rubricas não são comparáveis entre setores; hoje essas empresas ficam fora | Definir fórmulas e cobertura antes de ver retornos |
| H3 | Rentabilidade combinada com momentum, neutra por setor | Dois mecanismos distintos e documentados | Universo congelado; avaliação futura |
| H4 | Crescimento do CFO sobre o CFO total, com janela contabilística menos exigente | Menos exclusões por etiquetas e falta de trimestres | Comparar primeiro a cobertura, sem olhar a retornos |
| H5 | Qualidade e valor (tipo QARP) com limites de setor | Pagar menos por empresas melhores | Pré-registo; observação futura |
| H6 | Repartir o capital por vários calendários, com mais nomes | Retira o acaso da data de rebalanceamento | Observação futura; não escolher o calendário depois |

Ficam por considerar, do dossiê, hipóteses que exigem dados que não temos (por exemplo surpresas de
resultados face ao consenso da época).

## 14. Arquitetura recomendada para o Fin Lab (apenas recomendação)

Não se implementa, não se integra e não se faz paper trading nesta auditoria. O estado atual do Fin Lab não
foi inspecionado. A partir da secção VI do dossiê, com o que a auditoria ensinou:

1. **Dados**: ficheiros em bruto imutáveis com checksum; registo mestre de títulos com CIK por data e ligação
   de sucessores; composição do índice por data; cobertura publicada nome a nome.
2. **Contrato point-in-time**: cada facto tem a data em que ficou disponível; o motor não consegue ler nada
   posterior ao corte.
3. **Dois motores separados**: o de paridade, congelado, e o corrigido; versões de regras imutáveis.
4. **Cada execução** guarda um manifesto (commit, hash do protocolo, hashes dos dados, sementes, artefactos);
   qualquer número mostrado traz o run_id, o universo, a janela e o custo.
5. **Cálculo em Python e DuckDB num worker isolado**, com fila de trabalhos; API só de investigação e de
   leitura; **sem endpoints de ordens**.
6. **IA** apenas para propor hipóteses e auditar; nunca altera dados, resultados nem o holdout.
7. **Antes de qualquer serviço alojado**: rever as licenças das fontes (os dados não podem ser
   redistribuídos) e pôr os testes Python em CI.
8. **Paper trading só se** uma regra congelada passar um teste prospetivo, com decisão humana explícita.

## 15. Pontuações de 0 a 100

**Não são probabilidades de sucesso, nem uma recomendação.** São a rubrica congelada no protocolo, aplicada
por código (`validation/final_report.py`); os valores e todas as entradas estão em
`results/independent-audit/summary.json`.

| Pontuação | Critério |
|---|---|
| Qualidade metodológica | 100 menos 25 por P0, 10 por P1 e 3 por P2 não resolvidos no desenho original (mínimo 0) |
| Robustez | 40% pela fração de cenários (custo, posições, frequência, calendário) acima dos pesos iguais; 30% pelo percentil aleatório; 15% pela fração de subperíodos positivos; 15 pontos se o excesso se mantiver sem os 5 maiores contribuidores |
| Reprodutibilidade | 70% do estado (reproduzida 100, parcial 70, não 30, inconclusiva 10) e 30% da cobertura em % |
| Risco (maior = melhor) | 100 menos até 40 pela queda máxima (limite 60%), até 30 pelo peso máximo médio (limite 40%) e até 30 pelo pior período de 12 meses contra o SPY (limite 30 pp) |
| Potencial de investigação | 40% do estado corrigido (suportada 100, inconclusiva 50, refutada 10), 30% do racional económico e 30% da robustez |

{{table:scores}}

Escolhas que o protocolo não fixava e que foram feitas **nesta fase, já conhecidos os resultados**:

- Qualidade metodológica: contam os problemas do desenho original (F01, F02, F03, F04, F05, F06, F18, F19,
  F20, F21, F22, F27; a F05 não se aplica à S09). Problemas do código deste repositório não contam, nem a F17
  (apenas suspeita). A F02 conta para todas porque todas saíram da mesma busca. **A rubrica satura**: o valor
  antes do limite é negativo em todas, por isso o resultado é 0 para todas e não as distingue.
- Robustez, risco e potencial usam U_PIT, 2013-2025. A robustez muda muito com o universo (abaixo).
- "Pior período de 12 meses": janela de 252 sessões, rendimento da regra menos o do SPY.
- "Sem os 5 maiores": o excesso tem de ser positivo nas duas variantes (percentis originais e recalculados).
- Cobertura: a de U_PIT em 2013-2025.
- **O racional económico é um juízo do auditor, não um dado.** Cada 10 pontos mudam o potencial em 3.

{{table:score_inputs}}

{{table:rationale}}

Sensibilidade da robustez ao universo:

{{table:score_sensitivity}}

## 16. O que não foi possível confirmar

- Os dados originais perderam-se; tudo é reconstrução. A lista original das 150 empresas não foi guardada.
- A S09: parte da diferença é provavelmente o filtro da amostra (inferência); o resto fica por explicar.
- Os preços não foram verificados contra uma segunda fonte independente (salvo a comparação Yahoo e
  sp500-data nas 34); não há retornos de delisting do tipo CRSP; os movimentos extremos citados não foram
  confirmados localmente.
- Qual das fontes está certa nos dias de cisão (F17).
- Datas de anúncio das entradas e saídas do índice; identidade de algumas etiquetas; predecessores que falham
  o teste contabilístico ficam sem ligação.
- A sessão de 2026-12-10 não está incluída.
- Impostos, câmbio, spreads, liquidez e impacto de mercado.
- Qualquer capacidade preditiva futura: não existe período limpo.
- Esta auditoria foi feita por agentes de IA e não teve revisão humana independente.

## 17. Definição de concluído, ponto a ponto

| Pedido | Estado |
|---|---|
| Auditar repositório, documentos, estratégias, código e testes (P0-P3) | Cumprido |
| Reconstruir dados com acesso autorizado à SEC e disponibilidade point-in-time, incluindo reexpressões | Cumprido, com as limitações da secção 16 |
| Preços até à última sessão completa | **Parcial**: até 2026-12-09; falta a sessão de 2026-12-10 |
| Documentar fontes, cobertura, versões e checksums; não inventar nem redistribuir dados | Cumprido; os números só se verificam por completo com os dados locais |
| Replicar S01-S11 e controlos com o motor original | **Parcial**: S09 não reproduzida; o motor não é uma implementação de raiz |
| Avaliação corrigida: 2013-2025, 2026 reiniciado e contínuo, 2013 à última sessão, ranking atual, universo alargado | Cumprido; sem período nunca visto |
| Robustez: custos, posições, frequência e calendário, regimes, exclusões, 1000 aleatórias, bootstrap, walk-forward, testes múltiplos | Cumprido; sem carteiras aleatórias em U_SEEN nem em U150 (exceto S09) |
| Relatório final com vereditos e pontuações | Cumprido |
| Alterações em PRs pequenos e auditáveis | **Não cumprido como pedido**: o utilizador autorizou commits diretos em `develop`; não houve revisão por PR |
| Testes protegidos em CI | **Não cumprido** (F16) |
| Sem ordens, credenciais, dados pessoais ou implementação no Fin Lab | Cumprido |

## 18. Rastreabilidade

Os números das tabelas e dos textos de resultados são lidos dos ficheiros abaixo. As execuções têm `run_id` e
o sha256 do `run.json` local; os agregados de cobertura são identificados pelo sha256 do próprio ficheiro.
`python -m validation.final_report --check` e `tests/test_final_report.py` falham se o relatório deixar de
coincidir com eles. Documentos de cada fase: [LEGACY_REPLICATION.md](LEGACY_REPLICATION.md),
[ATTRIBUTION.md](ATTRIBUTION.md), [CORRECTED_RESULTS.md](CORRECTED_RESULTS.md),
[ROBUSTNESS.md](ROBUSTNESS.md), [INFERENCE.md](INFERENCE.md), [DATA_COVERAGE.md](DATA_COVERAGE.md).

{{table:traceability}}
