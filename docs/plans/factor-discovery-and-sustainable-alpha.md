# Plano — Descoberta de fatores e alfa sustentável

- **Date:** 2026-12-11
- **Status:** Done
- **Resume prompt:** ask
- **Next step:** nenhum; terminado com STOP. Falta o utilizador rever e fundir os PRs
- **Spec:** missão "Phase 2: Factor Discovery & Sustainable Alpha" (resumo abaixo); decisões confirmadas com o utilizador (abaixo).

## Missão (condensada)

Responder com honestidade se um método simples, robusto, economicamente fundamentado e reprodutível, só em posições longas, de médio ou longo prazo, bate o SPY depois de custos sem risco desproporcionado. 1 a 2 pp/ano já seria relevante, mas é uma referência e não um alvo. Uma resposta negativa é válida. As estratégias anteriores (S01 a S11) não se defendem: são hipóteses entre outras.

Ordem: integridade dos dados (fase 0), literatura (1), motor de fatores (2), avaliação individual (3), isolamento e combinações (4), carteiras (5), benchmarks e risco (6), controlo do sobreajuste (7), critérios de sucesso (8) e protocolo prospetivo (9). Entregáveis em `research/factor-discovery/` (RESEARCH_PLAN, LITERATURE_REVIEW, DATA_INTEGRITY, FACTOR_CATALOG, EXPERIMENT_PROTOCOL, FACTOR_RESULTS, PORTFOLIO_RESULTS, STATISTICAL_VALIDATION, NEGATIVE_RESULTS, PROSPECTIVE_PROTOCOL e FINAL_REPORT). Agregados em `results/factor-discovery/`; snapshots, posições, trades e séries diárias em `data/` (no gitignore).

## Decisões fixadas (não reabrir)

1. É permitido pesquisar e ler fontes públicas na web para verificar eventos, sem enviar dados do utilizador. Os documentos da SEC só se descarregam com um comando retomável que o **utilizador** corre na sua shell (agentes não passam o e-mail do User-Agent). Nada do plano fica bloqueado por esse comando: o que não for confirmado passa a incerteza com sensibilidade.
2. Sem dados pagos. A família E limita-se a medidas tipo SUE derivadas da SEC. Estimativas de analistas, revisões e guidance ficam registadas como "não testadas".
3. Os preços anteriores a 2013 (sp500-data, com linhas `crsp` de licença incerta) só se usam localmente, para fatores de preço, e só se publicam agregados. Servem de validação histórica complementar e não são prospetivos.
4. Git: PRs pequenos, empilhados em direção a `develop`, nunca fundidos pelo agente. Push com a conta gh `fabio7maia` (`gh auth switch -u fabio7maia`), voltando depois a `lusoai26`. Uma tarefa por commit (Conventional Commits).
5. O Opus planeia e sub-agentes Sonnet implementam. **Os sub-agentes não escrevem ficheiros `.md` de relatório**: escrevem código, testes, JSON e CSV. A sessão principal escreve os `.md` a partir do relatório de entrega (hand-back) de cada sub-agente e corre o construtor de tabelas (`validation/fd_report.py`, ver regras transversais).

## Factos verificados no repositório (12-2026), base das escolhas

- **Preços** (`data/normalized/sp500-v1/daily_prices_sp500.parquet`):
  - Nas linhas `source='yahoo'`, `close` está **ajustado a desdobramentos (splits)** até hoje (AAPL 2020-08-28 tem close 124,81, e o bruto foi 499,23). Nas linhas `crsp`, `tiingo` e `wiki`, `close` é **bruto** (CTXS 1996-06-05 passa de 75 para 35,75).
  - `stock_splits` vale 0 quando não há evento no Yahoo e 1,0 no CRSP e no Tiingo.
  - `adj_close` é o retorno total calculado pelo sp500-data: dividendos reinvestidos e cisões com o valor da filial no primeiro fecho (`sp500-repo/spinoffs.csv`, 233 eventos; `corporate_action_overrides.csv`, 1368 linhas; o `verification_report.txt` dá PASS 63).
  - SPY desde 1995-01-03. Cobertura de preço dos membros do índice ≈100% em todos os anos de 1995 a 2026.
- **Movimentos extremos em dias de membro:**
  - Desde 2013: 30 com |r|>40% e 293 com >25% (42 deles em 2025-2026).
  - De 1995 a 2012: 188 com >40% e 966 com >25%.
- **MRNA:** close 62,96 → 174,38 em 2026-08-19, volume 199M, fonte yahoo. Nas submissions locais (`sec-submissions-v1`) **não há 8-K da MRNA em 2026-08-19**: há 8-K em 07-31 (2.02), 09-01 (1.01, 2.03, 3.02, 8.01), 09-30, 11-06 e 11-13. Os documentos da SEC não confirmam diretamente o salto; é preciso uma fonte de mercado ou notícias.
- **`sp500pit-v3`:**
  - 126 liquidações (124 `series_end` ao último fecho e 2 `exit_gap`: SIVB, SBNY).
  - 8505 linhas HALT (8481 `unpriced_session`, quase todas fora de membro; 119 sessões-membro sem preço desde 2013).
  - Cada um dos 766 títulos tem uma linha de setor FALLBACK (SIC atual, efetiva em 1900-01-01), usada em 250 datas-membro no v3 (1227 era a cobertura v1).
  - 135 etiquetas com FF12 `Money`.
- **Fundamentais:**
  - `data/raw/sec-universe-v2` tem 917 companyfacts completos. Quantas empresas reportam cada etiqueta (de 917): NetIncomeLoss 902, Assets 914, CFO 906, OperatingIncomeLoss 765, GrossProfit 447 (CostOfRevenue 242, CostOfGoodsAndServicesSold 445), StockholdersEquity 884, LongTermDebt 737, PaymentsToAcquirePropertyPlantAndEquipment 706, EarningsPerShareDiluted 863, dei:EntityCommonStockSharesOutstanding 874, dei:EntityPublicFloat 898, WeightedAverageNumberOfDilutedSharesOutstanding 864.
  - `ingestion/normalize.py` usa uma allowlist global (`allowed_tags()`).
  - `validation/pit_data.PITData` **rejeita etiquetas fora de `factors.engine.TAGS`**. As etiquetas novas têm de ir numa tabela opcional nova (`OPTIONAL_TABLES`, compatível com os motores da auditoria).
- **Testes:** `unittest` com 26 ficheiros em `tests/`; sem pytest; venv em Python 3.11; não existe `.github/workflows/` (F16).
- **Poder estatístico:** o desvio-padrão do IC por coorte está entre 0,10 e 0,15 (`results/independent-audit/inference/ranking.json`). Com coortes mensais de 2013 a 2026 a 6M e erros HAC, o n efetivo fica perto de 25-30 e o IC mínimo detetável (80%, α=5% unilateral) fica perto de 0,05-0,07. Os ICs típicos em large caps são 0,02-0,04. **O mais provável é que quase nada seja significativo depois de correção; o plano trata isso como resultado legítimo.**
- **Já expostos na auditoria** (os ICs e as estratégias já foram vistos): M12, CFOGrowth, Profitability, CashQuality, ROIC, RevenueGrowth e QARP4. São "previamente expostos".
- **Disco:** 9,9 GB livres; `data/` ocupa ~1,2 GB. `ingestion/disk.ensure_disk` impõe um piso de 5 GiB.

## Abordagem

1. **Dados primeiro, sem olhar para fatores.** As decisões de integridade usam regras genéricas e nunca dependem de rankings nem de carteiras. As correções só entram com evidência registada. O resto fica como sensibilidade. Gera-se um dataset novo `sp500pit-v4` e um `sp500hist-v1` só de preços (1995-2012); o v3 fica intacto.
2. **Evoluir em vez de reescrever.**
   - `factors/panel.py` ganha um conjunto de fatores `fd-v1`, com funções puras num `factors/library.py` novo.
   - `validation/ranking_ic.py` ganha decis, spreads, monotonia e inferência HAC, mantendo intactas as assinaturas atuais.
   - As carteiras usam `backtesting/corrected.simulate` com `planner` próprio.
   - A estatística reutiliza `validation/inference.py` e `validation/robustness_audit.py`.
3. **Congelar antes de ver.** Primeiro o painel e um relatório de cobertura sem retornos. Depois o motor de avaliação, testado só com dados sintéticos. A seguir o protocolo congelado com hashes de código e dados. Só então a avaliação real, com uma guarda técnica que recusa correr sem protocolo congelado.
4. **Família pequena e defensável:** 14 fatores primários, 6 secundários não promovíveis e no máximo 8 compósitos. Carteiras só para o que passar os portões, no máximo 3 hipóteses, e com orçamento fixo de configurações.
5. **Registo de tudo:** cada configuração fica num registo append-only, incluindo as negativas e as que falham.

## Regras transversais (todas as fases)

- **Branches e PRs.** Ramo `research/fd-NN-<slug>`, criado a partir do ramo anterior (pilha linear). A base de cada PR é o ramo anterior; a base do fd-01 é `develop`. Nunca fundir.
- **Validação mínima de cada fase:** `.venv/bin/python -m unittest discover -s tests -v` (tudo passa ou é saltado com razão) e `pnpm check`. Comandos próprios da fase ficam indicados nela.
- **Separação de autoria.** Os sub-agentes escrevem `.py`, testes, `.json`, `.csv` e `.yml`. Os `.md` de `research/factor-discovery/` e este plano são escritos pela **sessão principal**. As tabelas numéricas dos `.md` são blocos `<!-- fd:NOME -->…<!-- /fd:NOME -->` preenchidos por `python -m validation.fd_report --write`, corrido pela sessão principal. `--check` falha se os blocos não coincidirem com o JSON.
- **Idioma.** Relatórios em pt-PT; código, chaves JSON e comentários em inglês, como no repositório.
- **Checkpoints.** Cada execução escreve `data/runs/fd/<run_id>/run.json` (commit, sha do protocolo, sha dos manifestos de dados, sha da configuração, seed, estado) e os seus artefactos. Uma configuração já `done` nunca volta a correr (cache por `config_sha`); `--force` exige razão e fica registado.
- **Registo.** `results/factor-discovery/registry.json` é append-only, com uma entrada por experiência: id, família, config, `config_sha`, `protocol_sha`, `run_id`, estado (`done`, `failed`, `skipped_budget`), ficheiro de resultado e sha.
- **Disco.** `ensure_disk` em cada escrita grande; o total gerado pelo projeto fica ≤ 2 GB (orçamento abaixo).
- **Antes do congelamento (fd-10) nenhum agente calcula retornos futuros de fatores, ICs ou carteiras sobre dados reais.** Os prompts dos sub-agentes das fases fd-03 a fd-09 incluem esta proibição. Os relatórios de cobertura mostram distribuições dos fatores e correlações entre fatores, nunca retornos.
- Correções de dados nunca se inventam: cada override aponta para uma linha de evidência com fonte.

## Desenho do protocolo pré-registado (conteúdo a congelar em fd-10)

### Notação e calendário

- `s` é a data do sinal: última sessão de cada mês (`factors.panel.signal_indices`). A execução é na sessão seguinte, `E` (primeira do mês).
- Um facto é visível em `s` se `available_date < s` (aceitação SEC, regra de `pit_data`). `TR(d)` é `total_return_close`.
- **TTM** de um fluxo: soma dos 4 trimestres da cadeia `factors.engine.quarters` + `chain(q, e, 8)`, com o trimestre mais recente `e` a cumprir `(s−e) ≤ 180 d`. O TTM anterior são os 4 trimestres seguintes da cadeia. Se não houver cadeia, usa-se o último anual (`annual`, 320-390 d) com fim `≥ s−456 d`, marcado como `ttm_source=annual`. Os trimestres de Q4 derivam-se de YTD menos 9M (já em `quarters`).
- **Instantâneo** (balanço): último valor com `period_end ≤ s` e `(s−e) ≤ 200 d`. `AvgAssets` é a média de Assets em `e` e em `e−1 ano` (±10 d, `near`).
- **Setor** em `s`: última linha de `sector_events` que não seja FALLBACK. Se não houver, `UNKNOWN`. A versão com FALLBACK existe só como sensibilidade.
- **MCAP(s)** = ações(τ) × Π(splits em (τ, s]) × close_bruto(s), onde:
  - ações(τ) = `dei:EntityCommonStockSharesOutstanding` mais recente (data de capa τ ≥ s−200 d, visível). Fallback: `WeightedAverageNumberOfDilutedSharesOutstanding` do último trimestre, marcado.
  - close_bruto: nas linhas yahoo, `close` × Π(splits posteriores na série); nas restantes, `close`. A base deteta-se por evento de split (o close salta pelo rácio ou não).
  - Fiabilidade: MCAP no fim do 2.º trimestre fiscal ÷ `dei:EntityPublicFloat` fora de [0,5; 5] → `mcap_unreliable` e fatores de valor em falta (apanha, por exemplo, BRK com ações em equivalente de classe A).
- **Dívida** = primeira disponível entre LongTermDebt, LongTermDebtAndCapitalLeaseObligations e (LongTermDebtNoncurrent + (LongTermDebtCurrent | DebtCurrent | 0)), mais (ShortTermBorrowings | 0). Se nenhuma etiqueta de longo prazo for visível, dívida = 0 com marca `debt_assumed_zero` (sensibilidade: excluir).
- **Financeiras:** FF12 `Money` (SIC 6000-6999) ficam fora dos fatores contabilísticos e de U_EVAL. Os fatores de preço também se avaliam em U_PIT completo.

### Fatores primários (família F_P, 14 testes)

| ID | Fator | Fórmula | Etiquetas e fallbacks | Sinal esperado | Exposto antes? |
|---|---|---|---|---|---|
| A1 | MOM_12_1 | TR(i−21)/TR(i−252)−1 | preço | + | sim (M12) |
| A2 | MOM_6_1 | TR(i−21)/TR(i−126)−1 | preço | + | não |
| A3 | RESMOM_12_1 | Resíduos e_k da regressão OLS de R_k (retorno total mensal, k=2..37; R_1 é o mês que acaba em s) sobre R_k do SPY, com ≥30 meses válidos. RESMOM = Σ_{k=2..12} e_k / sd(e_{2..12}) | preço, SPY | + | não |
| B1 | CFO_GROWTH | Definição atual (`factors.engine` CFOGrowth): (TTM CFO − TTM CFO anterior)/Assets em dates[4]; cadeia de 9 trimestres | NetCashProvidedByUsedInOperatingActivities → …ContinuingOperations (`primary_first`, v3) | + | sim |
| B2 | REV_GROWTH | TTM receita / TTM anterior − 1, com anterior > 0 | Revenues, RevenueFromContractWithCustomerExcludingAssessedTax, SalesRevenueNet, RevenueFromContractWithCustomerIncludingAssessedTax (ordem de `TAGS["rev"]` + a última) | **bilateral** (+ na pesquisa original, − em LSV 1994) | parcial |
| B3 | ASSET_GROWTH | Assets(e)/Assets(e−1 ano) − 1 | Assets | − | não |
| C1 | GP_A | TTM GrossProfit / AvgAssets | GrossProfit → TTM receita − TTM (CostOfRevenue → CostOfGoodsAndServicesSold → CostOfGoodsSold) | + | não |
| C2 | OP_A | TTM OperatingIncomeLoss / AvgAssets | OperatingIncomeLoss | + | sim (Profitability, anual) |
| C3 | ACCRUALS | (TTM NI − TTM CFO)/AvgAssets | `TAGS["ni"]`, CFO como B1 | − | sim (CashQuality) |
| D1 | EBIT_EV | TTM OperatingIncomeLoss / EV, com EV = MCAP + Dívida + (PreferredStockValue \| 0) + (MinorityInterest \| 0) − Caixa; EV ≤ 0 → em falta | Caixa: `TAGS["cash"]` | + | não |
| D2 | FCF_YIELD | (TTM CFO − TTM CapEx)/MCAP | CapEx: PaymentsToAcquirePropertyPlantAndEquipment → PaymentsToAcquireProductiveAssets; nenhuma visível → 0 marcado | + | não |
| D3 | BM | StockholdersEquity(e)/MCAP; ≤0 → em falta | → StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest − (MinorityInterest \| 0) | + | não |
| E1 | SUE | d_t = NI_q(t) − NI_q(t−4). SUE = d_e / sd(d nos 8 trimestres anteriores a e), com ≥6, e com (s−e) ≤ 135 d | NI trimestral via `quarters`; disponibilidade = aceitação do 10-Q/10-K (conservador) | + | não |
| F1 | LOW_VOL | −sd(retornos diários de TR, 252 sessões) × √252; ≥240 retornos válidos | preço | + | parcial (vol 63d) |

- **Secundários (família F_S, 6 testes, reportados com BH próprio, nunca promovíveis):** S1 MOM_3M = TR(i)/TR(i−63)−1; S2 MOM_IND_REL = A1 − mediana FF12 (PIT) de A1 em U_PIT; S3 MOM_PERSIST = fração de R_2..R_12 positivos; S4 ROIC (motor atual); S5 EP = TTM NI/MCAP; S6 LOW_BETA = −β de A3.
- **Controlos** (sem IC, só para atribuição e correlação): SIZE = ln MCAP; DV63 = mediana de close×volume em 63 sessões (o produto não depende da base de split); LEVERAGE = Dívida/Assets.
- **Não testados**, com razão em NEGATIVE_RESULTS: aceleração e consistência de crescimento, crescimento de EPS, ROE, estabilidade dos lucros, cobertura de juros, EV/EBITDA, valor relativo ao setor e ao próprio histórico, drawdown, risco de insolvência, iliquidez, estimativas de analistas, revisões e guidance. Justificação: poder estatístico, redundância e falta de dados PIT.
- Antes do congelamento só se aceitam mudanças a esta lista por razão documentada na literatura (fd-06), e F_P fica com ≤14 testes.

### Universos e regra de elegibilidade equivalente

- **U_PIT:** membros S&P 500 em `s` (v4), com identidade verificada, sem a classe de ação duplicada, não terminal e com preço em `s`.
- **U_EVAL(s) (primário):** U_PIT ∩ setor conhecido e ≠ Money ∩ `mcap_unreliable` falso ∩ **todos os 14 fatores primários presentes**. Regra de cobertura, aplicada no relatório de cobertura de fd-08 antes do congelamento: se a média de |U_EVAL| nos sinais exploratórios for < 250, retira-se da interseção o fator de menor cobertura e repete-se. Os fatores retirados avaliam-se só em U_OWN e isso fica escrito no protocolo.
- **U_OWN(f):** U_PIT ∩ fator presente (financeiras excluídas nos contabilísticos). É secundário.
- **U_PIT_ALL:** só para fatores de preço, inclui financeiras. É secundário.
- **U_UNSEEN:** U_EVAL sem o ledger de investigação anterior (`prior_research`). É portão de consistência.
- **HIST:** `sp500hist-v1`, membros de 1996 a 2012, só fatores de preço.

### Períodos

- **Exploratório (já visto):** sinais de 2012-12-31 até ao último sinal com horizonte completo antes de 2026-12-09. Subperíodos por data de sinal: 2012-12 a 2016-11, 2016-12 a 2020-11, 2020-12 ao fim.
- **Histórico complementar:** sinais de 1996-12 a 2012-12, mas só as coortes cujo horizonte acaba até 2012-12-31. A literatura de momentum já usou estes anos, por isso não é teste limpo.
- **Prospetivo:** primeiro sinal trimestral estritamente posterior ao commit do protocolo prospetivo (2026-12-31 se for congelado antes; senão 2027-03-31). Observação desde 2027; nenhum período histórico é holdout (F22).

### Horizontes, métrica primária e estatística

- Horizontes de 3, 6, 12, 24 e 36 meses. O retorno futuro vai do fecho de `E` à primeira sessão ≥ `E` + h meses (`ranking_ic.forward_return`): liquidação usada quando existe, `last_price` marcado, `no_entry_price` contado.
- **Métrica primária:** IC médio de Spearman entre o fator (com o sinal pré-registado aplicado) e o retorno total a **6 meses**, coortes mensais sobrepostas, em U_EVAL, no período exploratório.
- **Inferência (revista antes do congelamento):** t com erro de Hansen-Hodrick (kernel uniforme, h−1 desfasamentos; Newey-West com 2h se a variância não for positiva) e distribuição t de Student com df = max(1, floor(n/h)−1). O Newey-West com 6 desfasamentos, antes previsto, rejeitava cerca de 9% a um nível nominal de 5%; o estimador atual fica perto de 6%. p unilateral na direção pré-registada; bilateral em B2. IC de 95% por bootstrap estacionário (`inference.stationary_blocks`, bloco médio de 12 meses, 10 000 réplicas, seed 0).
- **Por coorte e fator:** IC; ICIR; % de IC>0; médias por quintil e por decil; Q1 − universo e Q1 − Q5; monotonia (média do Spearman entre posição do quintil e retorno; teste MR de Patton-Timmermann só descritivo); cobertura; nomes por coorte.
- **Anualização:** (média de r_Q1 − r_U a h meses) × 12/h, simples e declarada.
- **Coortes sem sobreposição:** de h em h meses a partir de janeiro, com t simples, só como verificação. A 24M e 36M são apenas descritivas.
- **Estabilidade:** subperíodos; por setor FF5 PIT (% de setores com IC no sentido certo); série temporal de IC.
- **Redundância:** média temporal do Spearman transversal entre fatores; correlação das séries de IC; regressões Fama-MacBeth de pares (ranks), com t HAC.
- **Correção múltipla:**
  - F_P (14): Holm 5% → "forte"; BH q ≤ 0,10 → "promissor".
  - F_S (6) e F_C (≤8): idem; F_S nunca é promovível.
  - Cada célula secundária (horizontes, universos, HIST) é reportada com o seu p cru e não promove nada.

### Portões de promoção de fatores (F_P) e de compósitos (F_C)

Um fator ou compósito é **promovido** (entra na fase 5) se cumprir **todos**:

1. Sinal do IC a 6M igual ao pré-registado; em B2, o sinal observado passa a direção usada.
2. BH q ≤ 0,10 na sua família.
3. IC médio a 6M ≥ 0,02.
4. IC a 3M e a 12M com o mesmo sinal.
5. ≥2 de 3 subperíodos com o mesmo sinal.
6. Q1 − U_EVAL ≥ +1,0 pp/ano (anualizado como acima).
7. Mesmo sinal em U_UNSEEN.
8. Fatores de preço: IC médio em HIST com o mesmo sinal.
9. Previamente expostos e blends CFO/momentum: o portão 7 exige também Q1 − universo > 0 em U_UNSEEN.

**Abandonado:** falha 1 ou 2. Todos os outros resultados ficam documentados em NEGATIVE_RESULTS.

### Compósitos pré-registados (fase 4)

Ranks percentuais (ordinais, empates pela média) em U_EVAL, com o sinal de cada fator aplicado.

- **Isolamento S02/S06:** w_CFO ∈ {1,0; 0,7; 0,5; 0,3; 0,0} em `w·rank(B1) + (1−w)·rank(A1)`. Os extremos já são B1 e A1; **F_C contém K2 (0,7), K3 (0,5) e K4 (0,3)**.
- **K6** QUAL_MOM = média(C1, A1). **K7** QARP = média(C1, D1). **K8** VALUE_MOM = média(D1, A1). **K9** QVM = média(C1, D1, A1).
- **K10** = média de todos os primários promovidos, só se houver ≥2. F_C tem no máximo 8 testes.
- Para a seleção de pesos aplica-se CV purgada com embargo (abaixo).

### Carteiras (fase 5, só hipóteses promovidas; no máximo 3, por ordem de t HAC do IC a 6M)

- **Especificação primária:** long-only; universo U_EVAL; top N=30 pelo score; pesos iguais.
  - Trimestral: sinais no fim de dezembro, março, junho e setembro; execução na primeira sessão do mês seguinte.
  - Banda: mantém um nome enquanto estiver no top 60 (2N) e for elegível; completa até 30 pelo topo.
  - Limite setorial: ≤30% dos nomes por setor FF12 PIT.
  - Custo de 10 pb por lado sobre o nocional transacionado (`fee=0.001`); motor `backtesting.corrected.simulate` com `planner`.
- **Grelha de sensibilidade** (um parâmetro de cada vez; reportada inteira; nunca serve para escolher):
  - N ∈ {5 (controlo histórico), 10, 20, 50, quintil de topo}
  - pesos ∈ {rank linear, 1/vol63 com teto de 2/N}
  - calendário: trimestral com 3 desfasamentos, semestral com 6, anual com 12
  - banda ∈ {sem}; limite setorial ∈ {sem}; custo ∈ {25 pb, 50 pb}
  - core-satellite 70/30 e 50/50 com SPY (`engine.combine`, sleeves em drift)
  - São ≤32 configurações por hipótese.
- **Isolamento S02/S06 (fase 4):** 5 pesos × {spec S02: PO5, 5 nomes, semestral jan/jul; spec S06: PO1, 5 nomes, trimestral}, motor corrigido, U_PIT, perfil v7, dataset v4, ou seja, 10 configurações. Corre-se ainda a reconciliação com o v3 (w=0,7 tem de reproduzir o S02 da auditoria, 20,91% em 2013-2025). A reconciliação é teste de regressão e não conta como experiência.
- **Orçamento total:** ≤ 120 configurações de carteira registadas no projeto; 1000 carteiras aleatórias por especificação primária (não contam).

### Benchmarks, risco e atribuição (fase 6)

- **Benchmarks:**
  - SPY (primário) e QQQ
  - EW U_EVAL e EW U_PIT, com o mesmo calendário
  - aleatórias: 1000 sorteios de N nomes de U_EVAL a cada rebalanceamento, mesmo calendário
  - aleatórias com o mesmo número de nomes por FF12 e aleatórias com os mesmos terços de β (S6)
  - fatores French (Mkt-RF, SMB, HML, RMW, CMA, Mom; `academic_monthly_returns`, até 2026-10), por regressão mensal com Newey-West de 6 lags (`inference.newey_west`)
  - Tudo em retorno total, USD e mesmo período.
- **Métricas** (estender `validation/metrics.summarize`): CAGR, retorno acumulado, queda máxima, Sharpe, Sortino, Calmar, IR, β, α CAPM diário e α FF5+Mom, tracking error, rotação, custos, HHI e peso máximo, tempo de recuperação (`longest_drawdown`), % de anos civis acima do SPY, excesso em janelas móveis de 1, 3 e 5 anos (mínimo, mediana, % positivas).
- **Atribuição do excesso sobre o SPY:**
  - (a) universo/pesos iguais = EW U_EVAL − SPY
  - (b) seleção = estratégia − EW U_EVAL
  - (c) setor (Brinson FF12 PIT contra EW)
  - (d) fatores conhecidos e β (regressão)
  - (e) concentração: quota dos 5 maiores contribuidores e excesso sem eles (método de exclusão de `robustness_audit`)
  - (f) momento de entrada: dispersão entre desfasamentos de calendário
  - (g) sorte de nomes: percentil contra aleatórias.

### Controlo do sobreajuste (fase 7)

- Holm e BH por família (acima). Na fase 7, Reality Check de White e SPA de Hansen (`inference.superior_ability`) sobre os excessos diários de todas as configurações registadas, contra o SPY e contra EW U_EVAL, com 5000 réplicas e bloco médio de 63.
- **DSR:** `inference.deflated_sharpe`, com ensaios = configurações registadas + 144 da auditoria e variância dos Sharpe entre configurações.
- **PBO (CSCV, Bailey et al.):** função nova em `validation/inference.py`, com retornos mensais das configurações e S=16 blocos.
- **CV purgada com embargo:** para escolher o peso CFO/momentum e o compósito (K2-K9), 5 dobras temporais, purga de h=6 meses de cada lado e embargo de 1 mês; escolhe-se pelo IC de treino e reporta-se o IC fora da amostra do procedimento. Não há outros parâmetros ajustados, por isso não há mais CV.
- **Walk-forward de seleção:** em cada janeiro desde 2016, escolhe-se entre as especificações primárias registadas a de melhor Sharpe nos 3 anos anteriores (`inference.chain`), comparada com a melhor a posteriori e com EW.
- Bootstrap emparelhado por blocos dos excessos, com bloco de 63 (já existe em `robustness_audit`).

### Critérios de sucesso (fase 8) para propor validação prospetiva

A especificação primária, no período exploratório, cumpre **todos**:

1. Excesso de CAGR sobre o SPY ≥ +1,0 pp/ano a 10 pb e ≥ +0,5 pp a 25 pb.
2. Excesso sobre EW U_EVAL ≥ +1,0 pp.
3. Queda máxima no máximo 5 pp pior que a do SPY; volatilidade ≤ 1,2× a do SPY; β ≤ 1,2.
4. Excesso positivo em ≥2 de 3 subperíodos e em ≥50% dos anos civis.
5. Excesso > 0 sem os 5 maiores contribuidores.
6. Percentil ≥ 90 contra as aleatórias.
7. Média dos desfasamentos de calendário ≥ +0,5 pp.
8. ≥70% das variantes da grelha com excesso > 0 sobre o SPY.
9. Fator ou compósito promovido (BH q ≤ 0,10).
10. Bootstrap emparelhado: p unilateral do excesso sobre EW ≤ 0,20.
11. Hipóteses de preço: excesso sobre EW em HIST ≥ 0.

Passar estes critérios significa **"evidência sugestiva suficiente para observar prospetivamente"**, não para investir. Falhar 1, 2 ou 6 → abandono. Zero hipóteses aprovadas é um resultado aceitável.

## Ponto de decisão de viabilidade: GO / HOLD / STOP (condição do utilizador, 2026-12-11)

Definido antes de qualquer resultado. Avalia-se no fim da fd-11, **só com os fatores individuais primários (F_P)**; os compósitos não entram, para não se salvar um resultado negativo com combinações. Aplica-se por código e congela-se no protocolo (fd-10).

- **Fator promovido:** cumpre todos os portões de promoção.
- **Fator com indício:** IC a 6M no sentido pré-registado, ≥ 0,02, com p unilateral HAC ≤ 0,05 sem correção; Q1 − U_EVAL ≥ +1,0 pp/ano; mesmo sinal em ≥2 de 3 subperíodos e em U_UNSEEN; nos fatores de preço, também em HIST.
- **Famílias:** momentum, crescimento, qualidade, valor, surpresa de resultados, risco.

| Decisão | Critério | O que se faz |
|---|---|---|
| **GO** | ≥1 fator promovido, que continua promovido em todas as sensibilidades de dados | Parar, apresentar a decisão e esperar pelo utilizador; só depois fd-12 a fd-15 |
| **HOLD** | Nenhum GO, mas indícios em ≥2 famílias diferentes (ou um promovido que não resiste às sensibilidades) | Parar e apresentar. Sem carteiras históricas, grelhas ou compósitos. Só congelar, no máximo, 3 hipóteses para observação futura (fd-15) |
| **STOP** | Tudo o resto | Terminar e documentar as conclusões (fd-15, sem hipóteses prospetivas). fd-12 a fd-14 ficam `Blocked: STOP` |

Regras que acompanham a decisão:

- A lista F_P fica fechada no congelamento. Não se acrescentam fatores, variantes, horizontes ou universos para compensar resultados negativos.
- Não se propõem dados pagos sem evidência concreta, vinda desta investigação, de que resolvem uma limitação material.
- Se o CFO Growth acrescenta valor ao momentum responde-se ao nível dos fatores na fd-11 (blends K2 a K4 e Fama-MacBeth, pré-registados e só descritivos). Não conta para a decisão.
- O custo do nosso tempo conta: antes da decisão só se faz o necessário para a tomar.

A priori, com a potência estatística disponível, STOP ou HOLD são mais prováveis do que GO.

## Armadilhas de dados e tratamento

- **Base de split do `close`:** é mista por fonte. Reconstruir o close bruto por evento e testar com splits sintéticos. MCAP nunca usa `adj_close`.
- **Ações em circulação:** a data de capa difere do fim do período. Multiclasses (GOOGL/GOOG, FOX, NWS, BRK) faltam no `dei` ou vêm noutra unidade. Usar o fallback ponderado e o filtro com EntityPublicFloat.
- **Liquidações em unidades de retorno total:** um override de preço de aquisição converte-se como `adj_close(último) × (valor_por_ação / close_bruto(último))`. CVR vale 0 no caso base e o nominal em sensibilidade.
- **Financeiras:** excluídas dos fatores contabilísticos. Bancos e seguradoras ficam como "não avaliados" e não como "maus".
- **Anos fiscais de 52/53 semanas:** as janelas de duração de `annual`/`quarters` toleram-nos. O crescimento homólogo num ano de 53 semanas fica inflacionado ~2%; documentado, sem correção.
- **Cash flow em YTD:** derivar Q2-Q4 por diferença com o mesmo início (`quarters`). Nunca somar YTDs.
- **Reexpressões:** o valor conhecido em `s` (as-of pela aceitação) vale também para os períodos de comparação.
- **Retornos de deslistagem:** nas liquidações 2013+ usa-se a evidência de fd-05. Em HIST: série que acaba enquanto membro, com queda >80% nas últimas 252 sessões → sensibilidade com retorno de deslistagem de −30% (Shumway 1997).
- **Setores anteriores a 2009:** não há SIC PIT, por isso em HIST não há métricas setoriais nem fatores relativos ao setor.
- **Sobrevivência antes de 2013:** HIST usa todas as etiquetas `membership_intervals` (incluindo as `-YYYYMM`). `sp500pit-v3` só tem etiquetas com membro desde 2013, por isso não serve para 2011-2012.
- **Dividendos:** `adj_close` reinveste no ex-date. Não há impostos (fora de âmbito).
- **Execução:** o preço de execução é o fecho em unidades de retorno total (F20 mantém-se; documentar). Os custos cobrem comissão e spread de forma agregada (10/25/50 pb).
- **Achados da fd-03:** 8 séries (52 observações membro-data) acabam depois da saída do índice sem liquidação registada (o retorno futuro usa o último preço: entram na sensibilidade das liquidações). A base do `close` deteta-se por evento, porque há `crsp-splice` com closes ajustados (sobretudo antes de 1995). A coluna `dividends` ainda tem o valor da cisão em 7 datas (não somar). `available_date < filed_date` é esperado (aceitação depois das 17h30). DF 2013-05-24 cai 50% sem ação registada.
- **Sensibilidades obrigatórias da fd-05** (lista em `research/factor-discovery/DATA_INTEGRITY.md`): DF 2013-05-24, DXC e FRC (dia anulado), SIVB/SBNY a zero, liquidações não resolvidas e séries sem liquidação a −30%/0%, direitos contingentes ao nominal, F17 com Yahoo, setor atual. Congelam-se no protocolo e a decisão GO tem de resistir a todas.
- **Disponibilidade do SUE:** conta a data do 10-Q, não a do 8-K 2.02 (conservador; limitação documentada).

## Fases

### fd-00 — Plano (sessão principal) — `research/fd-00-plan`

- Trabalho: este ficheiro em `docs/plans/factor-discovery-and-sustainable-alpha.md`; `research/factor-discovery/RESEARCH_PLAN.md` (resumo em pt-PT, sessão principal).
- Critérios:
  - [ ] Plano e RESEARCH_PLAN.md commitados
  - [ ] Push e PR aberto contra `develop`
- Validação: `pnpm check`.

### fd-01 — CI dos testes Python (fecha F16) — `research/fd-01-ci`

- Trabalho:
  - `.github/workflows/python-tests.yml`: push para develop/main e **todos** os `pull_request` (os PRs empilhados têm outro ramo como base), ubuntu-latest, Python 3.11, `pip install -r requirements-data.txt`, `python -m unittest discover -s tests -v`.
  - Correr os testes num clone limpo sem `data/` (no scratchpad). Cada teste que precise de dados locais leva `skipUnless` com razão.
  - Atualizar o estado de F16 em `results/independent-audit` não; isso vai só num texto escrito pela sessão principal em DATA_INTEGRITY.md.
- Critérios:
  - [ ] Testes passam num clone sem `data/`
  - [ ] Workflow verde no PR (`gh run list`)
- Risco: o push de workflows exige o scope `workflow` no token da conta `fabio7maia`. Se faltar, parar e pedir ao utilizador.

### fd-02 — Clarificar o prospetivo da auditoria — `research/fd-02-prospective-v2`

- Trabalho:
  - `results/independent-audit/frozen/prospective-v2.json`: `supersedes` com o sha256 do v1 (que fica inalterado); `universe: "U_PIT"` em todas as estratégias, com `original_universe` (U34/U150) preservado e campo `clarification` (o v1 diz U34 por estratégia e "universe U_PIT" nas regras; vale U_PIT, que foi o que sustentou a decisão sobre S02).
  - Teste `tests/test_prospective_v2.py`: o sha do v1 não muda, o v2 aponta para ele e `python -m validation.final_report --check` continua a passar.
- Critérios:
  - [ ] v1 byte a byte igual
  - [ ] Teste verde
  - [ ] Nota na README da auditoria (sessão principal)

### fd-03 — Varrimento de integridade (sem web, sem fatores) — `research/fd-03-integrity-scan`

- Trabalho: `validation/data_integrity.py` (DuckDB, sem rede). Saídas em `results/factor-discovery/integrity/` (CSV e JSON públicos só para 2013+; listas anteriores a 2013 em `data/validation/fd/` e só contagens no Git):
  1. `extreme_moves.csv`: dias-membro com |r|>25% desde 2013, com fonte, volume / mediana de 63d, reversão em 5 sessões, ação societária registada (splits, dividendos, `spinoffs.csv`, overrides), 2.ª fonte local (Yahoo `market34-v2`), 8-K no próprio dia ou na véspera (submissions locais, campo `items`) e classe automática (`booked_action`, `second_source_agrees`, `filing_same_day`, `needs_external_check`).
  2. `unpriced_member_sessions.csv`: as 119 sessões agrupadas em sequências e classificadas (no_trade_days, exit_gap, desconhecido).
  3. `settlements.csv`: as 126 liquidações, com CIK, último close bruto e de retorno total, notas do sp500-repo e 8-K com itens 2.01/3.01/5.01 próximos. Classe proposta: cash, stock, misto, falência, desconhecido.
  4. `spinoff_consistency.csv`: para cada evento de `spinoffs.csv` em membros 2013+, o retorno do detentor recalculado ((parent_close + ratio·spinco_close + cash)/parent_prev_close − 1) contra o retorno de `adj_close`, mais as diferenças com o Yahoo dos 9 eventos de F17 (reusar `validation/corporate_actions.py`).
  5. `split_basis.json`: contagem por fonte da base do `close` em cada split.
  6. `sector_fallback.csv`: datas-membro com setor FALLBACK, por etiqueta.
  7. `identity_review.csv`: não verificadas, nunca cobertas, classes duplicadas, sucessores falhados, Viatris 2019-12/2020-11, DF 2013-05-24, BBBY-202305.
  8. `fundamentals_availability.json`: 0 factos com `available_date < period_end` ou `< filed_date`, e contagens de 10-K/A.
  9. `forward_status.json`: para cada membro e fim de mês desde 2013, o estado do retorno futuro a 12M (sem valores). `last_price` tem de ser 0 ou explicado.
  - `datasets/sec_document_requests.csv` (cik, accession, motivo): 8-K e documentos de fusão relevantes para 3 e 4, e os 8-K da MRNA de 2026-08 e 2026-09.
- Critérios:
  - [ ] Todos os ficheiros gerados e testados com fixtures sintéticas (`tests/test_data_integrity.py`)
  - [ ] Nenhuma leitura de painel ou ranking
- Validação: `.venv/bin/python -m validation.data_integrity --check`

### fd-04 — Comando SEC para o utilizador — `research/fd-04-sec-docs`

- Trabalho:
  - `ingestion/sec_docs.py`, ao estilo de `sec_run.py` (reutilizar `Collector`, `ensure_disk`, ≤5 pedidos/s, paragem em 401/403, User-Agent só de `SEC_USER_AGENT`). Lê `datasets/sec_document_requests.csv` e descarrega o índice do filing e o documento principal mais os anexos EX-99.* para o snapshot `sec-docs-v1`, de forma retomável.
  - Confirmar os URLs do EDGAR na documentação oficial.
  - Testes com HTTP simulado.
- Critérios:
  - [ ] Testes verdes
  - [ ] Instruções no PR para o utilizador: `SEC_USER_AGENT="…" .venv/bin/python -m ingestion.sec_docs --accept-source-terms`
- O utilizador corre quando puder. Nenhuma fase espera por isto.

### fd-05 — Evidência externa e decisões de dados — `research/fd-05-evidence`

- Trabalho (sub-agente com WebSearch/WebFetch; não envia dados do utilizador; respeitar os termos; só pontos de dados isolados, nunca séries):
  - CSVs `datasets/price_event_evidence.csv`, `settlement_evidence.csv`, `spinoff_evidence.csv` e `halt_evidence.csv`. Esquema: `event_id, label, date, kind, claim, source_type, source_url, retrieved_on, observed_value, verdict(confirmed|contradicted|unresolved), action(none|override|sensitivity), override_value, notes`.
  - Prioridades:
    1. MRNA 2026-08-19: Nasdaq histórico, Stooq e notícias; preço e volume.
    2. Os 30 movimentos >40% e os `needs_external_check` de 2025-2026.
    3. Antes da decisão, só as liquidações por falência e os `exit_gap`; as restantes entram como sensibilidade (retorno final de −30% e 0% sobre o último preço) e só se verificam uma a uma se essa sensibilidade mudar a decisão GO/HOLD/STOP (termos do negócio; se o close bruto estiver a ≤2% do valor em dinheiro → confirmado; senão override convertido para unidades de retorno total).
    4. Rácios dos 9 eventos de F17.
    5. As sequências sem preço (suspensão ou falha da fonte).
  - Regra: um override exige uma fonte primária (empresa, bolsa ou SEC) ou duas secundárias independentes. Sem isso, `sensitivity`.
  - MRNA não resolvida → base mantida, mais as sensibilidades "dia anulado" e "MRNA excluída".
  - Gerar `datasets/price_overrides.csv` e `datasets/settlement_overrides.csv`, só com linhas com evidência.
  - Quando o snapshot `sec-docs-v1` existir: acrescentar a evidência SEC. Se mudar um valor depois do congelamento, entra como sensibilidade e não muda o primário.
- Sessão principal: `research/factor-discovery/DATA_INTEGRITY.md` (incluindo F16, F17, F20 e F22, e a incerteza quantificada).
- Critérios:
  - [ ] Cada linha com fonte
  - [ ] Contagem de confirmados, corrigidos e não resolvidos
  - [ ] Estado de F17 decidido ou mantido com razão

### fd-06 — Revisão da literatura — `research/fd-06-literature` (pode correr em paralelo com fd-01..05)

- Trabalho (sub-agente de pesquisa; entrega o conteúdo no relatório de entrega): por hipótese (A1-A3, B1-B3, C1-C3, D1-D3, E1, F1, S1-S6, K6-K9), registar mecanismo, evidência, contra-evidência (incluindo o declínio depois da publicação), custos, mineração de dados, replicação, dados necessários, risco de viés e se é implementável em long-only large cap.
- Citações completas com DOI ou SSRN, verificadas na fonte. Fontes mínimas:
  - Momentum: Jegadeesh & Titman 1993/2001; Carhart 1997; Asness, Moskowitz & Pedersen 2013; Daniel & Moskowitz 2016; Barroso & Santa-Clara 2015; Blitz, Huij & Martens 2011; Moskowitz & Grinblatt 1999; Novy-Marx 2012.
  - Qualidade e investimento: Novy-Marx 2013; Fama & French 2015; Ball et al. 2015/2016; Sloan 1996; Green, Hand & Soliman 2011; Cooper, Gulen & Schill 2008.
  - Valor: Lakonishok, Shleifer & Vishny 1994; Loughran & Wellman 2011; Gray & Vogel 2012; Israel, Laursen & Richardson 2020; Asness, Frazzini & Pedersen 2019.
  - Expectativas: Bernard & Thomas 1989; Martineau 2022.
  - Risco: Ang et al. 2006; Frazzini & Pedersen 2014; Baker, Bradley & Wurgler 2011.
  - Replicação e declínio: McLean & Pontiff 2016; Chordia, Subrahmanyam & Tong 2014; Harvey, Liu & Zhu 2016; Hou, Xue & Zhang 2020; Jensen, Kelly & Pedersen 2023.
  - Custos e long-only: Novy-Marx & Velikov 2016; Frazzini, Israel & Moskowitz 2018; Israel & Moskowitz 2013; Bessembinder 2018.
  - Inferência: White 2000; Hansen 2005; Bailey & López de Prado 2014; Bailey et al. 2017 (PBO); Shumway 1997.
- Sessão principal: `LITERATURE_REVIEW.md` e a primeira versão de `FACTOR_CATALOG.md`. Ajustes à lista de fatores só com razão de literatura, e só antes de fd-10.
- Critérios:
  - [ ] Cada hipótese com prós, contras e fontes verificadas
  - [ ] Lista final de F_P ≤14 confirmada

### fd-07 — Datasets v4 e HIST — `research/fd-07-datasets`

- Trabalho:
  - `ingestion/normalize.py`: parâmetro `--allowlist {audit,fd-v1}` (por omissão, audit, sem alterações). `FD_TAGS` = etiquetas da secção de fatores, mais `dei:EntityCommonStockSharesOutstanding`, `dei:EntityPublicFloat`, EPS e as etiquetas de ações ponderadas, com as unidades USD, shares e USD/shares. Gera o snapshot `data/normalized/sec-universe-v2-fd1`; o r13 fica intacto.
  - `validation/pit_data.py`: acrescentar a `OPTIONAL_TABLES` as tabelas `fundamental_facts_fd`, `price_detail` e `event_evidence`; PITData ignora-as.
  - `validation/pit_build.py`:
    - opções `--fd-facts`, `--price-overrides` e `--settlement-overrides`
    - tabela `fundamental_facts_fd` (security_id, taxonomy, tag, unit, form, period_start, period_end, available_date, value, filed_date), com a mesma regra de aceitação e de sucessores de `facts_rows`
    - tabela `price_detail` (close, volume, stock_splits, source)
    - tabela `event_evidence` (estado de halts, liquidações e movimentos)
    - Gera `data/pit/sp500pit-v4` e `pit34-v4`.
  - `validation/pit_build_hist.py`: `sp500hist-v1`, de 1995-01-03 a 2012-12-31, só preços. Todas as etiquetas com membro entre 1996 e 2012; `fundamental_facts` vazio; setor `UNKNOWN`; liquidações pelas mesmas funções (`trading_events`); `crsp_permnos.csv` como identidade opcional. Só local.
  - Testes de regressão: a cadeia dos motores da auditoria (PITData + painel audit-v1) dá exatamente os mesmos sinais em v4 e v3 nos nomes sem override; as diferenças listadas são só as dos overrides.
- Critérios:
  - [ ] Manifestos com checksums e hashes dos ficheiros de overrides
  - [ ] v3 inalterado
  - [ ] Teste de regressão verde
  - [ ] Espaço livre ≥ 7 GB
- Validação: `.venv/bin/python -m validation.pit_build --version v4 --facts sec-universe-v2-fd1 …` e `python -m validation.pit_build_hist`.

### fd-08 — Painel de fatores fd-v1 e cobertura (sem retornos) — `research/fd-08-factor-panel`

- Trabalho:
  - `factors/library.py`: funções puras por fator (assinatura: factos visíveis por etiqueta, preços até `s`, `price_detail`, índice `i`) que reutilizam `asof`, `annual`, `quarters`, `chain` e `near`.
  - `factors/market_cap.py`: close bruto, ações, MCAP e o filtro com EntityPublicFloat.
  - `factors/panel.py`: registo `FEATURE_SETS = {"audit-v1": …, "fd-v1": …, "fdhist-v1": …}`, modo `accepted_lt` estrito, colunas extra (`ttm_source`, `mcap_flag`, `debt_flag`, `sector_ff12`) e `read(panel_dir, feature_set=…)`. O comportamento por omissão não muda.
  - Saídas: `data/derived/panel-fd-v1` e `panel-fdhist-v1`.
  - `validation/fd_coverage.py` → `results/factor-discovery/coverage/`: cobertura por fator, ano e setor; tamanho de U_EVAL com a regra dos 250 aplicada; correlações transversais entre fatores; contagens de `ttm_source`, `mcap_unreliable` e `debt_assumed_zero`.
  - **Teste anti-lookahead:** cortar todos os preços e factos depois de `s` dá fatores idênticos.
  - Testes unitários por fórmula com fixtures sintéticas (splits, 53 semanas, YTD, multiclasse, EV≤0).
- Critérios:
  - [ ] Painéis construídos
  - [ ] Cobertura publicada
  - [ ] U_EVAL definido
  - [ ] Nenhum retorno futuro calculado
- Sessão principal: atualizar `FACTOR_CATALOG.md` com cobertura e correlações.

### fd-09 — Motor de avaliação (só dados sintéticos) — `research/fd-09-eval-engine`

- Trabalho:
  - `validation/ranking_ic.py`: `buckets(scores, returns, k)`, decis, Q1−Q5, monotonia, `ic_inference(ics, horizon)` (NW + bootstrap). As funções atuais ficam iguais.
  - `validation/factor_eval.py`: tabela de retornos futuros (cache em `data/derived/fd-forward-v1`), estados por nome, estatísticas por célula, portões lidos do JSON do protocolo, Fama-MacBeth, CV purgada.
  - `validation/fd_protocol.py`: `require_frozen()` verifica que o protocolo está no Git, sem alterações e com o sha igual ao de `protocol-fd-v1.sha256`; que o commit do congelamento é antecessor de HEAD; árvore limpa (`require_clean`); hashes de código e de dados iguais aos do protocolo ou a uma emenda commitada. Também o orçamento de experiências.
  - `validation/fd_registry.py`: registo e checkpoints.
  - (só depois de um GO, na fd-13) `validation/fd_portfolio.py`: planner (N, pesos, banda, limite setorial, calendário, core-satellite) sobre `corrected.simulate`; benchmarks aleatório, setorial e β.
  - `validation/inference.py`: `pbo_cscv`.
  - `validation/fd_report.py`: blocos markdown.
  - Tudo testado em `tests/pit_fixture.py`, alargado com as tabelas opcionais.
- Critérios:
  - [ ] Testes verdes
  - [ ] A guarda recusa correr sem protocolo (teste)
  - [ ] Nenhuma execução sobre dados reais

### fd-10 — Congelamento do protocolo — `research/fd-10-protocol-freeze`

- Trabalho:
  - `validation/fd_protocol.py --freeze` escreve `results/factor-discovery/frozen/protocol-fd-v1.json` e o `.sha256` correspondente, com todo o desenho acima:
    - fatores, fórmulas e etiquetas; sinais esperados
    - universos com U_EVAL concreto; períodos e horizontes
    - métrica e estatística; famílias e correções; limiares; orçamentos (F_P 14, F_S 6, F_C ≤8, ≤130 células na fase 3, ≤120 carteiras)
    - custos e benchmarks; sensibilidades de dados
    - seeds; ids e sha de `sp500pit-v4`, `sp500hist-v1` e dos painéis; os critérios GO/HOLD/STOP; hashes de `factors/library.py`, `factors/market_cap.py`, `factors/panel.py`, `validation/ranking_ic.py`, `validation/factor_eval.py`, `validation/inference.py` e `backtesting/corrected.py`
    - regra de emendas: uma emenda depois de resultados é "post hoc" e não promove nada.
  - Primeira entrada do registo.
  - Sessão principal: `EXPERIMENT_PROTOCOL.md`.
- Critérios:
  - [ ] Commit do protocolo **antes** de qualquer execução de fd-11
  - [ ] `--check` verde

### fd-11 — Avaliação individual (fase 3) — `research/fd-11-factor-results`

- Trabalho: `python -m validation.factor_eval --stage factors` → `results/factor-discovery/factors/{primary,secondary,cells,redundancy}.json`; registo atualizado com todas as células; sensibilidades de dados (MRNA, liquidações, setor FALLBACK).
- Sessão principal: `FACTOR_RESULTS.md` (e as negativas em NEGATIVE_RESULTS.md).
- Critérios:
  - [ ] 14 + 6 testes e todas as células declaradas
  - [ ] Portões aplicados por código
    - [ ] Decisão GO/HOLD/STOP calculada por código (`factors/decision.json`), escrita em FACTOR_RESULTS.md e apresentada ao utilizador **antes** de qualquer carteira
  - [ ] Lista de promovidos (pode ser vazia)

### fd-12 — Isolamento e combinações (fase 4) — `research/fd-12-isolation`

  Só com **GO** e confirmação do utilizador (o mesmo para a fd-13 e a fd-14).

- Trabalho:
  - ICs dos 5 blends CFO/momentum (no universo elegível v7 do S02 e em U_EVAL)
  - Fama-MacBeth do B1 controlando por A1 (a CFO acrescenta algo?)
  - 10 carteiras de isolamento S02/S06, mais a reconciliação v3
  - sobreposição de carteiras (Jaccard), contribuição por nome, com e sem MRNA
  - F_C (K2-K4, K6-K9, K10) com portões; CV purgada da escolha do peso
- Sessão principal: secção em FACTOR_RESULTS.md e PORTFOLIO_RESULTS.md (explicação de S02 e S06).
- Critérios:
  - [ ] A pergunta "a CFO acrescenta valor ao momentum?" respondida com números e incerteza

### fd-13 — Carteiras, benchmarks e risco (fases 5 e 6) — `research/fd-13-portfolios`

- Trabalho: só para promovidos (≤3): especificação primária, grelha, benchmarks, métricas, atribuição. Se não houver promovidos, regista-se "sem hipóteses promovidas" e a fase limita-se às 10 carteiras de isolamento com métricas completas.
- Sessão principal: `PORTFOLIO_RESULTS.md`.
- Critérios:
  - [ ] Todas as configurações registadas (≤120)
  - [ ] NAV e trades em `data/runs/fd`
  - [ ] Agregados em `results/factor-discovery/portfolios/`

### fd-14 — Validação estatística (fase 7) — `research/fd-14-statistics`

- Trabalho: RC/SPA, DSR, PBO, bootstraps, regressões FF5+Mom e walk-forward de seleção → `results/factor-discovery/statistics/`; critérios da fase 8 avaliados por código (`criteria.json`).
- Sessão principal: `STATISTICAL_VALIDATION.md`.
- Critérios:
  - [ ] Cada critério 1-11 com valor e passa/falha por hipótese

### fd-15 — Prospetivo e relatório final (fases 8 e 9) — `research/fd-15-final`

- Trabalho:
  - `validation/fd_prospective.py` escreve `results/factor-discovery/frozen/prospective-fd-v1.json`, com no máximo 3 hipóteses (zero é aceitável). Inclui fórmulas, pesos, universo, elegibilidade, calendário, N, custos, benchmarks, hashes de código e dados, e o primeiro sinal (regra acima).
  - Avaliação prospetiva: relatórios anuais apenas descritivos. Avaliação confirmatória aos 36 meses da primeira execução: sucesso fraco se o excesso de CAGR sobre o SPY ≥ 0 líquido, o excesso sobre EW U_EVAL ≥ 0 e o IC médio a 6M das coortes prospetivas > 0.
  - Qualquer mudança de código ou regra cria uma versão nova e reinicia o relógio. Sem ordens e sem paper trading.
- Sessão principal: `PROSPECTIVE_PROTOCOL.md`, `NEGATIVE_RESULTS.md` (completo) e `FINAL_REPORT.md` (resposta explícita: a evidência chega ou não para começar validação prospetiva; instruções de reprodução).
  - Plano com `Status: Done`.
- Critérios:
  - [ ] `fd_report --check` verde
  - [ ] Todos os entregáveis existem
  - [ ] Definição de concluído verificada ponto a ponto no relatório final

## Estado das fases

| Fase | Estado | Commit | Notas |
|---|---|---|---|
| fd-00 Plano | Done | d38a86e, 79ba3ac | PR #10 |
| fd-01 CI | Done | 8ca4d1a | PR #11; CI verde no GitHub, 177 testes, 1 saltado |
| fd-02 Prospetivo v2 da auditoria | Done | — | PR #13 |
| fd-03 Varrimento de integridade | Done | — | 126 liquidações (115 sem classe), 122 movimentos a verificar desde 2013 |
| fd-04 Comando SEC | Done | — | PR #15; o utilizador ainda não correu o comando |
| fd-05 Evidência externa | Done | — | PR da fd-05; sensibilidades em DATA_INTEGRITY.md |
| fd-06 Literatura | Done | — | 14 fatores primários mantidos |
| fd-07 Datasets v4/HIST | Done | — | PR #18 |
| fd-08 Painel e cobertura | Done | — | U_EVAL com 13 fatores, 275 nomes em média; C1 em U_OWN |
| fd-09 Motor de avaliação | Done | — | PR #19; só a parte anterior à decisão |
| fd-10 Congelamento | Done | — | protocolo ccbf5900, congelado antes de qualquer resultado |
| fd-11 Fatores | Done | — | decisão STOP; nenhum fator promovido; indício só no A2 |
| fd-12 Isolamento | Blocked | — | STOP |
| fd-13 Carteiras | Blocked | — | STOP |
| fd-14 Estatística | Blocked | — | STOP |
| fd-15 Prospetivo e final | Done | — | relatório final; zero hipóteses prospetivas |

## Orçamento de disco (livre hoje: 9,9 GB; piso: 5 GiB)

| Artefacto | Estimativa |
|---|---|
| `sec-universe-v2-fd1` | ≤ 80 MB |
| `sp500pit-v4` (+ `price_detail`) | ≤ 150 MB |
| `sp500hist-v1` | ≤ 120 MB |
| Painéis fd e fdhist | ≤ 60 MB |
| Retornos futuros em cache | ≤ 50 MB |
| `sec-docs-v1` (corrido pelo utilizador) | ≤ 300 MB |
| `data/runs/fd` (NAV/trades, gzip) | ≤ 1,2 GB |
| **Total** | **≤ 2 GB** (fica ≥ 7,9 GB livre) |

Se faltar espaço: apagar primeiro o cache de retornos futuros, que se reconstrói.

## Riscos

- **Poder estatístico baixo:** o mais provável é haver poucos ou nenhuns promovidos. Mitigação: dizê-lo à partida, portões pré-registados e HIST para os fatores de preço.
- **Família já parcialmente vista** (M12, CFO, rentabilidade, accruals): rótulo "previamente exposto" e portão U_UNSEEN reforçado.
- **Erros de MCAP** (base de split, multiclasse) contaminam D1-D3 e S5: filtro de float, testes sintéticos e sensibilidade a excluir marcados.
- **Fonte única de preços em 2025-2026** (Yahoo): fd-05 com fontes independentes; sem evidência, sensibilidade.
- **Licença das linhas `crsp`:** uso local e só agregados publicados.
- **Atraso do comando SEC:** não bloqueia; entra como sensibilidade.
- **Token sem scope `workflow`:** parar e pedir ao utilizador.
- **Calendário:** se o protocolo prospetivo não ficar pronto antes de 2026-12-31, o primeiro sinal passa para 2027-03-31.
- **Sub-agentes:** não escrevem `.md`; a sessão principal tem de redigir cada relatório a partir dos relatórios de entrega.
- Carteiras de 5 nomes (isolamento S02/S06) são muito ruidosas: reportar sempre com o intervalo e sem os 5 maiores.

## Fora de âmbito

Dados pagos; estimativas de analistas; ML complexo, otimização massiva e algoritmos genéticos; vendas a descoberto, alavancagem e derivados; impostos e câmbio (tudo em USD); spreads e impacto finos além de 10/25/50 pb; ordens, paper trading, integração Fin Lab e implantação; alterar `sp500pit-v3`, os resultados da auditoria ou o `prospective-v1.json`.

## Log

- 2026-12-11: o utilizador acrescentou o ponto de decisão GO/HOLD/STOP, definido antes de qualquer resultado.
- 2026-12-11: plano escrito (Opus) a partir das decisões confirmadas. Verificados no código e nos dados: a base de split por fonte, os eventos MRNA, a cobertura de etiquetas, as liquidações e halts do v3, a cobertura de preços desde 1995, o poder estatístico e o disco. Próximo: fd-01.
- 2026-12-11: fd-11 corrida uma vez; decisão STOP (nenhum fator promovido, indício só no A2). fd-12 a fd-14 bloqueadas pelo STOP. fd-15 concluída. Os PRs empilhados (#10 em diante) estão por fundir.
