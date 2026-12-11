# Catálogo de fatores (versão 1, fd-06)

Fórmulas e sinais como no plano. TR é o retorno total, i o índice da data de sinal e e o último trimestre visível. "Anterior" é o conhecimento prévio na auditoria. JT é Jegadeesh & Titman.

## Primários (F_P, 14)

| ID | Fator | Fórmula | Sinal | Fontes | Exposição anterior |
|---|---|---|---|---|---|
| A1 | MOM_12_1 | TR(i−21)/TR(i−252)−1 | + | JT 1993, 2001; Carhart 1997 | sim (M12) |
| A2 | MOM_6_1 | TR(i−21)/TR(i−126)−1 | + | JT 1993; contra: Novy-Marx 2012 | não |
| A3 | RESMOM_12_1 | OLS de R_k sobre SPY, k=2..37, ≥30 meses; Σ_{k=2..12} e_k / sd(e_{2..12}) | + | Blitz et al. 2011 | não |
| B1 | CFO_GROWTH | (TTM CFO − TTM CFO anterior)/Assets em dates[4]; cadeia de 9 trimestres | + | sem fonte direta | sim |
| B2 | REV_GROWTH | TTM receita / TTM anterior − 1 (anterior > 0) | bilateral | LSV 1994 (−) | parcial |
| B3 | ASSET_GROWTH | Assets(e)/Assets(e−1 ano) − 1 | − | Cooper et al. 2008; Fama & French 2015; contra: FF 2008 | não |
| C1 | GP_A | TTM GrossProfit / AvgAssets | + | Novy-Marx 2013 | não |
| C2 | OP_A | TTM OperatingIncomeLoss / AvgAssets | + | Ball et al. 2015 (definição diferente) | sim (Profitability, anual) |
| C3 | ACCRUALS | (TTM NI − TTM CFO)/AvgAssets | − | Sloan 1996; contra: Green et al. 2011 | sim (CashQuality) |
| D1 | EBIT_EV | TTM OperatingIncomeLoss / (MCAP + Dívida + Preferred + Minority − Caixa); EV ≤ 0 em falta | + | Loughran & Wellman 2011; Gray & Vogel 2012 | não |
| D2 | FCF_YIELD | (TTM CFO − TTM CapEx)/MCAP | + | Gray & Vogel 2012 (usam FCF/TEV) | não |
| D3 | BM | StockholdersEquity(e)/MCAP; ≤ 0 em falta | + | LSV 1994; contra: Arnott et al. 2021 | não |
| E1 | SUE | d_e / sd(d nos 8 trimestres anteriores), d_t = NI_q(t) − NI_q(t−4); ≥ 6; (s−e) ≤ 135 d | + | Bernard & Thomas 1989; contra: Martineau 2022 | não |
| F1 | LOW_VOL | −sd(retornos diários, 252 sessões)×√252; ≥ 240 válidos | + | Ang et al. 2006; Baker et al. 2011; contra: Bali & Cakici 2008 | parcial (vol 63d) |

## Secundários (F_S, nunca promovíveis)

| ID | Fator | Fórmula | Sinal | Fontes | Exposição anterior |
|---|---|---|---|---|---|
| S1 | MOM_3M | TR(i)/TR(i−63)−1 | + | JT 1993 (horizontes curtos) | não indicada no plano |
| S2 | MOM_IND_REL | A1 − mediana FF12 de A1 em U_PIT | + | Moskowitz & Grinblatt 1999 (tensão) | deriva de A1 (M12) |
| S3 | MOM_PERSIST | fração de R_2..R_12 positivos | + | Da et al. 2014 (medida diferente) | não indicada |
| S4 | ROIC | motor atual | + | sem fonte direta verificada | sim |
| S5 | EP | TTM NI/MCAP | + | Basu 1977; LSV 1994 | não indicada |
| S6 | LOW_BETA | −β da regressão de A3 | + | Frazzini & Pedersen 2014; contra: Novy-Marx & Velikov 2022 | não indicada |

## Compósitos (F_C)

Média de ranks percentuais em U_EVAL, com o sinal de cada fator aplicado.

| ID | Fórmula | Sinal | Fontes | Exposição anterior |
|---|---|---|---|---|
| K2 | 0,7·rank(B1) + 0,3·rank(A1) | + | interna | sim |
| K3 | 0,5·rank(B1) + 0,5·rank(A1) | + | interna | sim, por componentes |
| K4 | 0,3·rank(B1) + 0,7·rank(A1) | + | interna | sim, por componentes |
| K6 | média(C1, A1) | + | Novy-Marx 2013; JT | A1 vista |
| K7 | média(C1, D1) | + | Novy-Marx 2013 | parente de QARP4 |
| K8 | média(D1, A1) | + | Asness et al. 2013 | A1 vista |
| K9 | média(C1, D1, A1) | + | Asness et al. 2013; Fitzgibbons et al. | A1 vista |
| K10 | média dos primários promovidos (se ≥ 2) | + | seleção interna | depende dos componentes |

## Notas

- Os controlos SIZE, DV63 e LEVERAGE não têm teste de IC.
- A "exposição anterior" segue o plano. Onde o plano nada diz, está "não indicada" e deve ser confirmada contra a auditoria.
- Ligações, DOI e níveis de verificação estão na revisão da literatura. DOI de Asness et al. (2013) e de JT (1993): não confirmados em página própria.
- JT (1993): DOI 10.1111/j.1540-6261.1993.tb04702.x, por confirmar.
