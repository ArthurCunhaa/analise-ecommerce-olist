# Vendas, Entregas e Satisfação no E-commerce Brasileiro (Olist)

Análise de dados de ponta a ponta com **Python, SQL e Power BI** sobre cerca de 100 mil
pedidos reais de e-commerce no Brasil (jan/2017 a ago/2018).

> 🤖 **Projeto desenvolvido com auxílio de Inteligência Artificial** (Claude, da Anthropic).
> Veja como a I.A. foi usada na seção [Uso de I.A.](#uso-de-ia).

![Dashboard - Visão Geral](reports/dashboard/1_visao_geral.jpg)

## Pergunta de negócio

> **O que impulsiona as vendas e o que deixa o cliente insatisfeito?**

1. Como as vendas evoluíram e onde estão concentradas (categorias e estados)?
2. **Atrasar a entrega derruba a avaliação do cliente?** Quanto?
3. Onde e quando os atrasos acontecem?
4. Quanto o frete pesa em cada região?
5. Os clientes voltam a comprar?

## Principais resultados

| Indicador | Valor |
|---|---|
| Receita (produtos, sem frete) | R$ 13,4 milhões |
| Pedidos | 97.910 |
| Ticket médio | R$ 137,37 |
| Entregas no prazo | 93,2% |
| Nota média | 4,12 de 5 |

- **O atraso derruba a satisfação.** Pedidos no prazo têm nota média **4,29**; os atrasados, **2,27**.
  Com 8 a 14 dias de atraso, **80%** das notas são 1 ou 2. Os testes de Mann-Whitney
  (p < 0,001; efeito grande, r = 0,64) confirmam a diferença.
- **Os atrasos se concentram.** Em mar/2018, 19% das entregas atrasaram (a média é 6,8%).
  Maranhão (17,5%) e Ceará (13,8%) lideram, contra 4,5% em SP.
- **O frete pesa mais longe do Sudeste.** No Norte ele equivale a 22,7% do valor dos
  produtos; no Sudeste, 15,2%.
- **Quase ninguém volta.** Só 3% dos clientes compraram mais de uma vez.
- **As vendas são concentradas.** SP, RJ e MG somam 63% da receita. As 10 maiores
  categorias somam 62%.

![Nota por atraso](reports/graficos/03_nota_por_atraso.png)

O relatório completo, com recomendações, teste estatístico e limitações, está em
[reports/relatorio.md](reports/relatorio.md).

## Dashboard Power BI

São 3 páginas, com filtros de ano e região: **Visão Geral**, **Entregas e Satisfação** e
**Clientes e Frete**. O arquivo é [powerbi/dashboard_olist.pbix](powerbi/dashboard_olist.pbix).

| Entregas e Satisfação | Clientes e Frete |
|---|---|
| ![](reports/dashboard/2_entregas_satisfacao.jpg) | ![](reports/dashboard/3_clientes_frete.jpg) |

O modelo é um **esquema estrela**: `fato_pedido` e `fato_item`, mais as dimensões cliente,
produto, vendedor e calendário. Há 14 medidas DAX, entre elas a comparação com o ano
anterior (`SAMEPERIODLASTYEAR`) e o uso de `CROSSFILTER` para filtrar pedidos por categoria
de produto. Todas estão em [powerbi/medidas_dax.dax](powerbi/medidas_dax.dax).
O dashboard também existe como projeto **PBIP** (arquivos de texto). Ele é gerado por
código, o que permite versioná-lo no Git.

## Como o projeto funciona

```
Kaggle ─► Python (download + limpeza) ─► SQLite (modelo estrela) ─► SQL (análises)
                                              │                         │
                                              │                         ▼
                                              │             Python (estatística + gráficos)
                                              ▼                         │
                                   Parquet ─► Power BI            relatorio.md
```

| Etapa | Arquivo | O que faz |
|---|---|---|
| 1 | [src/etapa1_baixar_dados.py](src/etapa1_baixar_dados.py) | Baixa a base pública da Olist com `kagglehub` |
| 2 | [src/etapa2_limpar_e_carregar.py](src/etapa2_limpar_e_carregar.py) | Limpa e transforma com pandas e carrega no SQLite |
| — | [sql/01_schema.sql](sql/01_schema.sql) | Tabelas, chaves, índices e view |
| 3 | [sql/02_consultas_analise.sql](sql/02_consultas_analise.sql) | 12 consultas: CTEs, funções de janela (`LAG`, `RANK`, `SUM OVER`), curva ABC |
| 3 | [src/etapa3_analise.py](src/etapa3_analise.py) | Roda as consultas, faz testes estatísticos (scipy), gera gráficos e relatório |
| 4 | [src/etapa4_exportar_powerbi.py](src/etapa4_exportar_powerbi.py) | Exporta o modelo em Parquet e cria a tabela calendário |
| 5 | [src/etapa5_gerar_pbip.py](src/etapa5_gerar_pbip.py) | Gera o dashboard do Power BI (modelo TMDL + relatório PBIR) |

### Decisões de limpeza

Estão registradas em [reports/qualidade_dados.md](reports/qualidade_dados.md):

- **Período:** só meses completos (jan/2017 a ago/2018). 2016 tem poucos pedidos e set–out/2018 estão incompletos.
- **Pedidos válidos:** cancelados e indisponíveis ficam fora das métricas de venda (1.182 pedidos).
- **Avaliações:** 551 avaliações extras do mesmo pedido foram descartadas; ficou a mais recente.
- **Entregas:** atraso = data de entrega − prazo prometido. Pedidos "entregues" sem data de entrega contam como não entregues.
- **Categorias:** os nomes viraram texto legível com acentos; 610 produtos sem categoria viraram "Sem categoria".

## Como rodar

Requisitos: Python 3.11+ e Power BI Desktop. Os dados são baixados automaticamente do Kaggle, sem login.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Depois abra `powerbi/dashboard_olist.pbix` e clique em **Atualizar**. O dashboard lê os
arquivos de `powerbi/dados/`. Se você clonar o projeto em outra pasta, ajuste o caminho em
**Transformar dados → Configurações da fonte de dados**.

## Uso de I.A.

Este projeto foi desenvolvido com o auxílio do **Claude (Anthropic)**,
Ele auxiliou a partir das minhas instruções no desenvolvimento do código Python,e nas consultas SQL. Também redigiu as primeiras versões do relatório
e deste README.

Como a I.A. pode errar, os resultados foram conferidos de forma cruzada. Os números do
dashboard Power BI batem com os das consultas SQL (receita, pedidos, ticket médio,
crescimento e % no prazo). As decisões de limpeza estão documentadas para que qualquer
pessoa possa revisá-las.

## Fonte dos dados

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
disponível no Kaggle sob a licença CC BY-NC-SA 4.0. São dados reais e anonimizados,
disponibilizados pela Olist.
