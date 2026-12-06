# Análise de vendas, entregas e satisfação — E-commerce Olist

> Projeto desenvolvido com auxílio de Inteligência Artificial (Claude, da Anthropic). Veja a seção *Uso de I.A.* no README.

**Período analisado:** jan/2017 a ago/2018 · **Fonte:** Brazilian E-Commerce Public Dataset by Olist (Kaggle) · Receita = valor dos produtos, sem frete, de pedidos não cancelados.

## Indicadores principais

| Indicador | Valor |
|---|---|
| Receita | R$ 13.449.530 |
| Pedidos | 97.910 |
| Clientes (pessoas) | 94.707 |
| Ticket médio | R$ 137,37 |
| Nota média de avaliação | 4,12 de 5 |
| Entregas no prazo | 93,2% |

## Principais descobertas

1. **Crescimento forte.** De jan a ago, a receita cresceu 138,3% de 2017 para 2018, e os pedidos 137,3%. O maior mês foi nov/2017 (Black Friday).
2. **Atraso derruba a satisfação.** Pedidos entregues no prazo têm nota média 4,29. Os atrasados, 2,27. Com atraso de 8 a 14 dias, 80% das notas são 1 ou 2, contra 9% nas entregas no prazo. A diferença é estatisticamente significativa (Mann-Whitney, p < 0,001; r = 0,64, efeito grande).
3. **Atrasos concentrados no tempo e no espaço.** Em 2018-03, 19,0% das entregas atrasaram, contra 6,8% na média. Por estado, MA (17,5%) e CE (13,8%) lideram. SP tem só 4,5%.
4. **Vendas concentradas.** SP, RJ e MG somam 63,4% da receita. As 10 maiores categorias somam 62,4%, lideradas por Beleza e saúde e Relógios e presentes.
5. **O frete pesa mais longe do Sudeste.** No Norte, o frete equivale a 22,7% do valor dos produtos. No Sudeste, 15,2%.
6. **Quase ninguém volta a comprar.** Só 3,0% dos clientes fizeram mais de um pedido no período.
7. **Cartão de crédito domina.** É usado em 75,5% dos pedidos, com média de 3,6 parcelas. O boleto vem em seguida, com 19,9%.

## Recomendações

- **Prometer prazos realistas e monitorar atrasos.** O atraso é o fator mais ligado a notas ruins. Avisar o cliente antes de o prazo estourar pode reduzir o impacto.
- **Reforçar a logística no Nordeste e no Norte** (MA, CE, BA). Lá o atraso é maior e o frete pesa mais. Centros de distribuição ou transportadoras regionais podem ajudar.
- **Planejar a capacidade para picos.** A Black Friday e fev–mar/2018 tiveram picos de atraso.
- **Criar ações de recompra** (cupom pós-entrega, e-mail, programa de fidelidade). Com 97% de clientes de um único pedido, há espaço grande para crescer.

## Teste estatístico — atraso x nota

| | No prazo | Atrasado |
|---|---|---|
| Pedidos avaliados | 89.182 | 6.378 |
| Nota média | 4,29 | 2,27 |

- **Mann-Whitney U** (H1: notas no prazo > notas atrasadas): p < 0,001. Correlação rank-biserial r = 0,64 (efeito grande).
- **Spearman** entre dias de atraso e nota: ρ = -0,177 (p < 0,001). A correlação é fraca na base toda, porque a maioria das entregas chega antes do prazo e quase não muda a nota. O efeito forte aparece quando o prazo é ultrapassado (gráfico 3).
- Usamos testes não paramétricos porque a nota é ordinal (1 a 5) e não segue distribuição normal. Correlação não prova causa, mas o efeito é consistente e grande.

## Limitações

- A base cobre uma parte das vendas de um marketplace entre 2017 e 2018. Os padrões podem ter mudado desde então.
- O crescimento de 2017 para 2018 reflete também a expansão da própria Olist nessa fase. Não deve ser lido como crescimento de mercado.
- Os dados foram anonimizados pela Olist, então a recompra pode estar subestimada. Se um mesmo cliente aparecer com identificadores diferentes, não há como juntá-lo.
- A nota é dada só por quem respondeu à avaliação. Pedidos sem avaliação ficaram fora do teste.

## Gráficos

![01_receita_mensal](graficos/01_receita_mensal.png)
![02_top_categorias](graficos/02_top_categorias.png)
![03_nota_por_atraso](graficos/03_nota_por_atraso.png)
![04_atraso_por_estado](graficos/04_atraso_por_estado.png)
![05_atraso_mensal](graficos/05_atraso_mensal.png)
![06_frete_por_regiao](graficos/06_frete_por_regiao.png)
