# Revisão da literatura (fd-06)

**Nível de verificação.** As referências foram confirmadas em resultados de pesquisa ou páginas abertas. Li sobretudo resumos, registos bibliográficos e sínteses, não os textos integrais, salvo excertos de LSV (1994). Os números citados são os que vi. "NV" significa não verificado. Os mecanismos e os juízos sobre viés e implementabilidade são, em parte, avaliação minha.

## 1. Momentum (A1–A3, S1–S3)

**Mecanismo.** Reação lenta à informação ou sobrerreação adiada. Também há leituras baseadas em risco.

**A favor**
- Jegadeesh & Titman (JT) (1993): comprar vencedores e vender perdedores deu retornos positivos a 3–12 meses ([JF 48(1)](https://econpapers.repec.org/RePEc:bla:jfinan:v:48:y:1993:i:1:p:65-91)).
- JT (2001): persistiu nos anos 90, com reversões aos 4–5 anos ([10.1111/0022-1082.00342](https://ideas.repec.org/a/bla/jfinan/v56y2001i2p699-720.html)).
- Carhart (1997) usa-o como quarto fator ([10.1111/j.1540-6261.1997.tb03808.x](https://econpapers.repec.org/RePEc:bla:jfinan:v:52:y:1997:i:1:p:57-82)).
- Asness, Moskowitz & Pedersen (2013): valor e momentum em oito mercados e classes, negativamente correlacionados entre si ([JF 68](https://pages.stern.nyu.edu/~lpederse/papers/ValMomEverywhere.pdf); DOI NV).
- Hong, Lim & Stein (2000): difusão lenta de informação ([NBER w6553](https://www.nber.org/papers/w6553)).

**Contra**
- Hong, Lim & Stein: o efeito diminui com a dimensão, excluídas as empresas mais pequenas.
- Daniel & Moskowitz (2016): há quedas raras e prolongadas, em estados de pânico e recuperação brusca, ligadas à opcionalidade dos perdedores ([10.1016/j.jfineco.2015.12.002](https://econpapers.repec.org/RePEc:eee:jfinec:v:122:y:2016:i:2:p:221-247)).
- Barroso & Santa-Clara (2015): gerir a volatilidade reduz muito as quedas e cerca de duplica o Sharpe ([10.1016/j.jfineco.2014.11.010](https://econpapers.repec.org/RePEc:eee:jfinec:v:116:y:2015:i:1:p:111-120)). O plano não faz essa gestão.
- O'Connor (2026) argumenta que o fator UMD estagnou desde cerca de 2003 ([Econ Journal Watch 23(2)](https://econjwatch.org/file_download/1438/OConnorSept2026.pdf)). É um autor único, num periódico de crítica, e o teste é sobre o UMD, não sobre o S&P 500.

**Momentum residual (A3).** Blitz, Huij & Martens (2011): ordenar por resíduos reduz as exposições variáveis aos fatores Fama–French ([10.1016/j.jempfin.2011.01.003](https://econpapers.repec.org/RePEc:eee:empfin:v:18:y:2011:i:3:p:506-521)). O A3 do plano usa só o SPY como fator, pelo que é uma variante e não uma replicação.

**Horizonte (A2, S1).** Novy-Marx (2012): o desempenho de t−12 a t−7 prevê melhor do que o recente, sobretudo nas ações maiores e mais líquidas ([10.1016/j.jfineco.2011.05.003](https://econpapers.repec.org/RePEc:eee:jfinec:v:103:y:2012:i:3:p:429-453)). Isto reduz a expectativa para A2 (6-1) e ainda mais para S1, que inclui o último mês. A contaminação de S1 por reversão de curto prazo é juízo meu (fonte NV).

**Indústria (S2).** Moskowitz & Grinblatt (1999): o momentum setorial explica grande parte do individual ([10.1111/0022-1082.00146](https://econpapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:4:p:1249-1290)). Logo, S2 (relativo ao setor) pode perder sinal, em troca de menor concentração.

**Persistência (S3).** Da, Gurun & Warachka (2014): informação contínua gera momentum mais forte ([RFS 27(7)](https://ink.library.smu.edu.sg/lkcsb_research/2994)). A medida ID não é a fração de meses positivos de S3. A medida de consistência de Grinblatt & Moskowitz (2004) só a vi citada por terceiros.

**Dados:** só preços com retorno total. **Viés:** sobrevivência e deslistagens (relevante em 1996–2012), e M12 já visto. **Long-only large cap:** implementável, com rotação elevada. Israel & Moskowitz (2013) atribuem cerca de metade do lucro do momentum à perna longa ([JFE 108(2)](https://ideas.repec.org/a/eee/jfinec/v108y2013i2p275-301.html)).

## 2. Crescimento e investimento (B1–B3)

**B1, crescimento do CFO escalado pelos ativos.** Não encontrei literatura que valide esta definição. É uma hipótese interna, já vista na auditoria. A evidência sobre rentabilidade em caixa (secção 3) é sobre o nível, não sobre o crescimento. Deve ser tratada como a de maior risco de mineração de dados.

**B2, crescimento da receita**
- Lakonishok, Shleifer & Vishny (LSV) (1994): crescimento passado elevado é extrapolado em excesso. Nos decis equiponderados de 1968–1989, o de menor crescimento de vendas a 5 anos rendeu 19,5%/ano e o de maior 12,7% ([JF 49(5)](https://econpapers.repec.org/RePEc:bla:jfinan:v:49:y:1994:i:5:p:1541-78); [PDF](https://www.suredividend.com/wp-content/uploads/2017/07/Contrarian-Investment-Extrapolation-and-Risk.pdf)).
- Contra o sinal positivo: o B2 usa crescimento a 1 ano, pelo que não replica LSV.
- Jegadeesh & Livnat (2006) estudam surpresas de receita, não o nível de crescimento. Na versão de trabalho, não há drift nas grandes empresas ([PDF](https://pages.stern.nyu.edu/~jlivnat/JAE%20submission.pdf)).
- O teste bilateral é adequado.

**B3, crescimento dos ativos**
- Mecanismo: sobreinvestimento, extrapolação ou menor custo de capital (teoria q).
- A favor: Cooper, Gulen & Schill (2008) encontram previsibilidade que persiste nas grandes empresas ([10.1111/j.1540-6261.2008.01370.x](https://econpapers.repec.org/RePEc:bla:jfinan:v:63:y:2008:i:4:p:1609-1651)). Fama & French (2015) incluem investimento no modelo de cinco fatores ([10.1016/j.jfineco.2014.10.010](https://econpapers.repec.org/RePEc:eee:jfinec:v:116:y:2015:i:1:p:1-22)).
- Contra: Fama & French (2008) não encontram a anomalia nas grandes ações, que são mais de 90% da capitalização ([JF 63(4)](https://econpapers.repec.org/RePEc:bla:jfinan:v:63:y:2008:i:4:p:1653-1678)). Cooper, Gulen & Ion (2024) mostram que o poder do fator vem sobretudo de inventários e contas a receber ([10.1016/j.jfineco.2023.103746](https://experts.arizona.edu/en/publications/the-use-of-asset-growth-in-empirical-asset-pricing-models/)).

**Dados:** CFO, receita e ativos point-in-time. **Viés:** mudanças de etiquetas (ASC 606), fusões e reexpressões. **Implementável:** sim, com rotação baixa, mas expectativa fraca em large caps.

## 3. Qualidade (C1–C3, S4)

**Mecanismo.** O mercado subavalia lucros persistentes, e fixa-se no lucro sem separar caixa de acréscimos.

**A favor**
- Novy-Marx (2013): lucro bruto/ativos prevê retornos quase tão bem como o book-to-market e melhora o valor, sobretudo em ações grandes e líquidas ([10.1016/j.jfineco.2013.01.003](https://econpapers.repec.org/RePEc:eee:jfinec:v:108:y:2013:i:1:p:1-28)).
- Asness, Frazzini & Pedersen (2019): qualidade menos "junk" com retornos ajustados ao risco significativos nos EUA e 24 países ([10.1007/s11142-018-9470-2](https://link.springer.com/10.1007/s11142-018-9470-2)). É long-short e a definição de qualidade é composta.
- Sloan (1996): acréscimos elevados antecedem retornos anormais baixos ([The Accounting Review 71(3)](https://www.cuhk.edu.hk/acy2/workshop/June2009Wasley/1996TAR).pdf)).

**Contra**
- Ball et al. (2015): o lucro líquido com o mesmo deflator prevê como o lucro bruto. A rentabilidade operacional que propõem é mais forte ([10.1016/j.jfineco.2015.02.004](https://econpapers.repec.org/RePEc:eee:jfinec:v:117:y:2015:i:2:p:225-248)). A definição deles não é o `OperatingIncomeLoss`/ativos de C2.
- Ball et al. (2016): a rentabilidade operacional em caixa absorve o efeito dos acréscimos ([10.1016/j.jfineco.2016.03.002](https://econpapers.repec.org/RePEc:eee:jfinec:v:121:y:2016:i:1:p:28-45)).
- Green, Hand & Soliman (2011): os retornos da anomalia dos acréscimos desvaneceram-se, o que atribuem a mais capital de arbitragem ([10.1287/mnsc.1110.1320](https://econpapers.repec.org/RePEc:inm:ormnsc:v:57:y:2011:i:5:p:797-816)).
- Fama & French (2008): a relação dos acréscimos é mais fraca nas grandes ações.

**S4, ROIC.** Não verifiquei uma fonte académica específica (NV). O parente mais próximo é o fator ROE do modelo q de Hou, Xue & Zhang ([NBER w18435](https://www.nber.org/papers/w18435)), com outra definição e frequência.

**Dados:** lucro bruto (ou receita menos custo), resultado operacional, resultado líquido, CFO e ativos. **Viés:** `GrossProfit` falta em muitas empresas (447 de 917 no repositório), e a derivação cria heterogeneidade setorial. C2 e C3 já foram vistos. **Implementável:** sim, com rotação baixa.

## 4. Valor (D1–D3, S5)

**Mecanismo.** Prémio de risco, ou extrapolação excessiva do crescimento (LSV).

**A favor**
- Basu (1977): P/E baixo, que suporta S5 ([JF 32(3)](https://www.bibsonomy.org/bibtex/139bff0e39710ceb4ab44600a20a7aa7d)).
- LSV (1994).
- Loughran & Wellman (2011): o múltiplo EV/EBITDA prevê retornos, com um prémio de fator de 5,28%/ano ([JFQA 46(6)](https://econpapers.repec.org/RePEc:cup:jfinqa:v:46:y:2012:i:06:p:1629-1650_00)).
- Gray & Vogel (2012): EBITDA/TEV foi a melhor métrica em 1971–2010 ([JPM](https://alphaarchitect.com/wp-content/uploads/2022/11/AAJPMFall12AnalyzingValuationMeasures.pdf)). D1 usa EBIT/EV, que é próximo mas não igual.

**Contra**
- Uma atualização dos mesmos autores reporta fraqueza dos múltiplos empresariais em 2011–2015 ([síntese](https://alphaarchitect.com/2016/04/06/update-on-the-valuation-metric-horserace-2012-2015/)).
- Israel, Laursen & Richardson (2020) reconhecem uma década fraca, mas rejeitam que o valor esteja morto ([SSRN 3554267](https://www.ivey.uwo.ca/media/3790890/is-systematic-value-investing-dead.pdf)).
- Arnott et al. (2021): o P/B ignora intangíveis e grande parte da fraqueza é reavaliação relativa ([10.1080/0015198X.2020.1842704](https://scholars.duke.edu/publication/1472748)). Afeta sobretudo D3.
- Fama & French (2015): o fator valor torna-se redundante com rentabilidade e investimento na sua amostra.

**Dados:** MCAP, dívida, caixa, EBIT, CFO, CapEx e capital próprio. **Viés:** é a família mais exposta a erros de ações em circulação e splits. Capital próprio negativo é excluído. **Implementável:** sim. Israel & Moskowitz atribuem cerca de 60% do lucro do valor à perna longa, e a venda a descoberto pesa mais no valor à medida que a dimensão diminui.

## 5. Surpresa de resultados (E1)

**Mecanismo.** Subreação aos resultados anunciados.

**A favor:** Bernard & Thomas (1989) ([JAR 27](https://econpapers.repec.org/RePEc:bla:joares:v:27:y:1989:i::p:1-36)).

**Contra**
- Martineau (2022): o drift começou a desaparecer das ações que não são microcaps em 2001 e tinha desaparecido em 2006 ([Critical Finance Review 11(3–4)](https://ideas.repec.org/a/now/jnlcfr/104.00000122.html)).
- Há contestação em artigos recentes, mas a [síntese da UCLA Anderson](https://anderson-review.ucla.edu/is-post-earnings-announcement-drift-a-thing-again) nota que não filtram microcaps.

**Dados:** NI trimestral e data de disponibilidade. **Viés:** usar a aceitação do 10-Q é posterior ao anúncio e perde a parte inicial do drift. Um SUE sem estimativas de analistas é um proxy. **Implementável:** sim, mas com a expectativa mais baixa da família.

## 6. Risco (F1, S6)

**Mecanismo.** Restrições de alavancagem e mandatos contra benchmark mantêm ações de risco alto caras.

**A favor**
- Ang et al. (2006): volatilidade idiossincrática alta antecede retornos muito baixos ([10.1111/j.1540-6261.2006.00836.x](https://econpapers.repec.org/RePEc:bla:jfinan:v:61:y:2006:i:1:p:259-299)).
- Frazzini & Pedersen (2014), betting against beta ([10.1016/j.jfineco.2013.10.005](https://research-api.cbs.dk/ws/portalfiles/portal/60082899/lasse_heje_pedersen_et_al_betting_against_beta_publishersversion.pdf)).
- Baker, Bradley & Wurgler (2011): em 1968–2008, o baixo risco superou o alto, também só em large caps ([SSRN 1745108](https://papers.ssrn.com/abstract=1745108)).

**Contra**
- Bali & Cakici (2008): a relação da volatilidade idiossincrática não é robusta à ponderação, aos breakpoints e à estimação ([JFQA 43(1)](https://econpapers.repec.org/RePEc:cup:jfinqa:v:43:y:2008:i:01:p:29-58_00)).
- Novy-Marx & Velikov (2022) criticam a construção do BAB e a dependência de ponderações favoráveis a pequenas empresas ([versão de trabalho](https://mysimon.rochester.edu/novy-marx/research/BABAB.pdf)).

**Nota crítica.** A anomalia é sobretudo uma afirmação sobre retorno ajustado ao risco. O plano mede IC e Q1−universo em retorno total bruto. Num período de mercado forte, F1 e S6 podem falhar os portões mesmo que a teoria esteja certa. Deve ficar escrito antes do congelamento. F1 usa volatilidade total, não idiossincrática.

**Dados:** preços e SPY. **Viés:** baixo. **Implementável:** sim, com rotação baixa e risco de concentração setorial.

## 7. Compósitos (K2–K4, K6–K10)

**Mecanismo.** Diversificar sinais pouco ou negativamente correlacionados.

**A favor:** Asness et al. (2013) para valor com momentum, Novy-Marx (2013) para rentabilidade com valor, e Fitzgibbons et al. (AQR): integrar scores em vez de misturar carteiras melhorou o excesso em cerca de 1%/ano nos seus testes ([AQR](https://www.aqr.com/library/journal-articles/long-only-style-investing); a revista indicada diverge entre fontes).

**Contra:** a escolha de combinações e pesos é uma fonte de sobreajuste. Os blends com CFO (K2–K4) não têm suporte externo e já são parcialmente conhecidos. K10 depende da seleção na própria amostra, pelo que o seu resultado é otimista por construção.

**Dados e viés:** os dos componentes, e a interseção em U_EVAL reduz a cobertura. **Implementável:** sim.

## 8. Construção de carteiras

- **Pesos iguais.** DeMiguel, Garlappi & Uppal (2009): nenhum dos 14 modelos testados bateu 1/N de forma consistente fora da amostra ([RFS 22(5)](https://econpapers.repec.org/RePEc:oup:rfinst:v:22:y:2009:i:5:p:1915-1953)).
- **Banda.** Novy-Marx & Velikov (2016): exigir mais para entrar do que para manter é a mitigação de custos mais eficaz ([RFS 29(1)](https://econpapers.repec.org/RePEc:oup:rfinst:v:29:y:2016:i:1:p:104-147.)).
- **Concentração.** Bessembinder (2018): 4% das empresas explicam todo o ganho líquido do mercado dos EUA desde 1926 face a bilhetes do Tesouro ([JFE 129(3)](https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:3:p:440-457)). Carteiras de 5 nomes têm resultados muito dependentes de poucos títulos.
- **Equiponderação.** O excesso face ao SPY mistura um efeito de dimensão com a seleção. O benchmark EW U_EVAL do plano separa-os.

## 9. Questões transversais

**Declínio pós-publicação**
- McLean & Pontiff (2016): em 97 preditores, os retornos são 26% menores fora da amostra e 58% menores após publicação ([10.1111/jofi.12365](https://onlinelibrary.wiley.com/doi/abs/10.1111/jofi.12365)).
- Chordia, Subrahmanyam & Tong (2014): os lucros de anomalias caíram cerca de metade desde a decimalização ([10.1016/j.jacceco.2014.06.001](https://econpapers.repec.org/RePEc:eee:jaecon:v:58:y:2014:i:1:p:41-58)).
- Chen & Welch (2026, pré-publicação): em cerca de 200 carteiras long-short, a mediana mensal passa de 48 pb (todas as ações, até 2005) para 19 pb após 2005, 26 pb sem microcaps e 7 pb com ambos os filtros ([arXiv 2607.06502](https://arxiv.org/abs/2607.06502)).

**Custos**
- Novy-Marx & Velikov (2016): a maioria das anomalias com rotação mensal abaixo de 50% mantém spreads líquidos significativos com mitigação, poucas acima disso.
- Frazzini, Israel & Moskowitz (2018): com dados de execução próprios, custos uma ordem de grandeza abaixo de estimativas anteriores ([SSRN 3229719](https://papers.ssrn.com/abstract=3229719)). São custos de um grande gestor, não de um investidor individual.
- Chen & Velikov (2023): em 204 anomalias, após spreads, publicação e era moderna, a média líquida é cerca de 4 pb/mês ([JFQA 58(3)](https://econpapers.repec.org/RePEc:cup:jfinqa:v:58:y:2023:i:3:p:968-1004_2); DOI NV).

**Replicação e mineração de dados**
- Harvey, Liu & Zhu (2016): um fator novo deve exigir t > 3,0 ([10.1093/rfs/hhv059](https://econpapers.repec.org/RePEc:oup:rfinst:v:29:y:2016:i:1:p:5-68.)).
- Hou, Xue & Zhang (2020): com microcaps mitigadas, 65% de 452 anomalias falham |t| ≥ 1,96, e 82% com limiar múltiplo ([RFS 33(5)](https://ideas.repec.org/a/oup/rfinst/v33y2020i5p2019-2133..html)).
- Contraponto: Jensen, Kelly & Pedersen (2023) concluem que a maioria dos fatores replica e funciona fora da amostra em 93 países ([10.1111/jofi.13249](https://research.cbs.dk/en/publications/is-there-a-replication-crisis-in-finance/)). Replicar não implica excesso explorável em S&P 500 long-only.

**Inferência**
- White (2000), Reality Check ([10.1111/1468-0262.00152](https://www.econometricsociety.org/publications/econometrica/2000/09/01/reality-check-data-snooping)).
- Hansen (2005), SPA ([10.1198/073500105000000063](https://typeset.io/pdf/a-test-for-superior-predictive-ability-1fbgz05jht.pdf)).
- Bailey & López de Prado (2014), Sharpe deflacionado ([SSRN 2460551](https://papers.ssrn.com/abstract=2460551)).
- Bailey et al., PBO ([SSRN 2326253](https://papers.ssrn.com/abstract=2326253); 10.21314/JCF.2016.322).
- Os critérios do plano (BH q ≤ 0,10) são menos exigentes que t > 3. "Promissor" não deve ler-se como descoberta.

**Deslistagens.** Shumway (1997) documenta um viés por retornos de deslistagem omitidos no CRSP ([JF 52(1)](https://econpapers.repec.org/RePEc:bla:jfinan:v:52:y:1997:i:1:p:327-40)). **O valor de −30% usado no plano não foi verificado na fonte** e deve ser confirmado no texto integral. Shumway & Warther (1999) usam −55% para o Nasdaq.

**Long-only em large caps.** A perna longa capta parte relevante dos prémios, mas a maior parte da evidência acima é long-short e inclui empresas pequenas. A priori, é plausível um excesso pequeno, difícil de distinguir de zero com cerca de 13 anos de dados. Um resultado negativo seria coerente com a literatura.

## 10. Conclusão sobre a lista primária

**Não há razão suficiente para alterar os 14 fatores.** A literatura é contraditória nos pontos que poderiam justificar cortes (B3, momentum, valor), e retirar um fator agora com base em "expectativa baixa" reduziria a informação das negativas.

Ressalvas a registar antes de fd-10, sem mudar a família:
1. **A2:** redundante com A1, e Novy-Marx favorece o horizonte intermédio.
2. **A3:** residualização só com o mercado, não FF3.
3. **B1:** sem suporte externo direto.
4. **B2:** o horizonte de 1 ano difere do de LSV.
5. **C2/C3:** não são as medidas de Ball et al. A rentabilidade operacional em caixa tem melhor suporte, mas acrescentá-la excederia o máximo de 14 e exigiria etiquetas de capital circulante. Fica como "não testada".
6. **E1:** expectativa muito baixa em large caps.
7. **F1:** a teoria prevê sobretudo retorno ajustado ao risco, não retorno bruto.
