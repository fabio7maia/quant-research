# Fase 2: descoberta de fatores. Plano de investigação

Data: 2026-12-11. Plano operacional completo, com o estado de cada fase:
[docs/plans/factor-discovery-and-sustainable-alpha.md](../../docs/plans/factor-discovery-and-sustainable-alpha.md).
Não é aconselhamento de investimento e não autoriza ordens.

**Estado (2026-12-11): concluído com STOP.** Ver [FINAL_REPORT.md](FINAL_REPORT.md).

## Pergunta

Existe um método quantitativo simples, robusto, economicamente fundamentado e reprodutível que apresente
evidência credível de superar o S&P 500 passivo (SPY) a médio e longo prazo, depois de custos e sem risco
desproporcionado? "Não" é uma resposta válida.

## Ordem de trabalho

1. **Dados primeiro**, sem calcular fatores nem retornos futuros: movimentos extremos, liquidações,
   cisões, suspensões, setores e identidades.
2. **Literatura** a favor e contra cada hipótese.
3. **Painel de fatores** e cobertura, ainda sem retornos.
4. **Protocolo congelado**, com hashes de código e de dados, antes de qualquer resultado.
5. **Fatores um a um**, depois combinações, e só então carteiras para o que passar os critérios.
6. **Estatística** com correção para testes múltiplos e, no máximo, três hipóteses para observar desde 2027.

## Ponto de decisão: GO, HOLD ou STOP

Depois da avaliação individual dos fatores e antes de qualquer carteira. Critérios fixados antes de haver
resultados:

- **GO:** pelo menos um fator passa todos os critérios (incluindo a correção para testes múltiplos e pelo
  menos +1 ponto por ano no melhor quintil face ao universo) e resiste às dúvidas sobre os dados.
- **HOLD:** nenhum passa, mas há indícios em pelo menos duas famílias diferentes. Observa-se o futuro, sem
  carteiras históricas nem mais otimização.
- **STOP:** tudo o resto. A investigação termina e documentam-se as conclusões.

Não se acrescentam fatores depois de ver resultados, nem se propõem dados pagos sem evidência de que resolvem
uma limitação concreta.

## O que se sabe à partida

- **Poder estatístico baixo.** Com o historial de 2013 a 2026, o IC médio mínimo detetável fica perto de
  0,05 a 0,07, e os ICs habituais em grandes empresas são de 0,02 a 0,04. É provável que poucos fatores, ou
  nenhum, sejam significativos depois de correção.
- **2013-2026 não é um período novo.** Os preços de 1996 a 2012 servem de validação complementar apenas para
  fatores de preço, e a literatura de momentum já os usou.
- **Parte das hipóteses já foi vista** na auditoria (momentum, crescimento do CFO, rentabilidade,
  qualidade do caixa, ROIC). Terão um critério adicional.

## Fontes e limites

Sem dados pagos; estimativas de analistas ficam como não testadas. Eventos verificados em fontes públicas e,
quando o utilizador correr o comando de descarga, em documentos da SEC. As linhas de preço marcadas `crsp`
têm licença incerta: uso só local, publicam-se apenas agregados.
