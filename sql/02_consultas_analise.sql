-- =============================================================
-- Consultas de análise - E-commerce Olist (jan/2017 a ago/2018)
-- Cada bloco começa com "-- name: <nome>" para o Python
-- (src/etapa3_analise.py) executar uma a uma. Também rodam em
-- qualquer cliente SQLite (DB Browser for SQLite, DBeaver).
-- Receita = soma do preço dos itens (sem frete) de pedidos válidos.
-- =============================================================

-- name: kpis_gerais
SELECT
    (SELECT COUNT(*) FROM fato_pedido WHERE pedido_valido = 1)                     AS pedidos,
    (SELECT COUNT(DISTINCT id_cliente_unico) FROM fato_pedido WHERE pedido_valido = 1) AS clientes,
    ROUND(SUM(preco), 2)                                                           AS receita,
    ROUND(SUM(frete), 2)                                                           AS frete,
    ROUND(SUM(preco) / COUNT(DISTINCT id_pedido), 2)                               AS ticket_medio,
    (SELECT ROUND(AVG(nota_avaliacao), 2) FROM fato_pedido WHERE pedido_valido = 1) AS nota_media,
    (SELECT ROUND(AVG(situacao_entrega = 'No prazo') * 100, 1)
       FROM fato_pedido WHERE situacao_entrega <> 'Não entregue')                  AS pct_no_prazo
FROM vw_itens;

-- name: receita_mensal
SELECT
    ano_mes,
    ROUND(SUM(preco), 2)        AS receita,
    COUNT(DISTINCT id_pedido)   AS pedidos
FROM vw_itens
GROUP BY ano_mes
ORDER BY ano_mes;

-- name: crescimento_jan_ago
-- Compara o mesmo período (jan-ago) dos dois anos, já que 2018 vai só até agosto
WITH por_ano AS (
    SELECT ano,
           SUM(preco)                AS receita,
           COUNT(DISTINCT id_pedido) AS pedidos
    FROM vw_itens
    WHERE CAST(strftime('%m', data_compra) AS INTEGER) <= 8
    GROUP BY ano
)
SELECT
    ano,
    ROUND(receita, 2) AS receita,
    pedidos,
    ROUND((receita / LAG(receita) OVER (ORDER BY ano) - 1) * 100, 1) AS cresc_receita_pct,
    ROUND((pedidos * 1.0 / LAG(pedidos) OVER (ORDER BY ano) - 1) * 100, 1) AS cresc_pedidos_pct
FROM por_ano;

-- name: top_categorias
-- Curva ABC (Pareto): participação e participação acumulada de cada categoria
WITH cat AS (
    SELECT categoria, SUM(preco) AS receita, COUNT(DISTINCT id_pedido) AS pedidos
    FROM vw_itens
    GROUP BY categoria
)
SELECT
    RANK() OVER (ORDER BY receita DESC)                                    AS ranking,
    categoria,
    ROUND(receita, 2)                                                      AS receita,
    pedidos,
    ROUND(receita * 100.0 / SUM(receita) OVER (), 1)                       AS participacao_pct,
    ROUND(SUM(receita) OVER (ORDER BY receita DESC) * 100.0 / SUM(receita) OVER (), 1)
                                                                           AS acumulado_pct
FROM cat
ORDER BY receita DESC
LIMIT 15;

-- name: receita_por_estado
SELECT
    estado,
    regiao,
    COUNT(DISTINCT id_cliente_unico)                       AS clientes,
    ROUND(SUM(preco), 2)                                   AS receita,
    ROUND(SUM(preco) / COUNT(DISTINCT id_pedido), 2)       AS ticket_medio,
    ROUND(SUM(preco) * 100.0 / (SELECT SUM(preco) FROM vw_itens), 1) AS participacao_pct
FROM vw_itens
GROUP BY estado, regiao
ORDER BY receita DESC;

-- name: frete_por_regiao
-- Quanto o frete pesa em relação ao valor dos produtos
SELECT
    regiao,
    ROUND(AVG(frete), 2)                      AS frete_medio_item,
    ROUND(SUM(frete) * 100.0 / SUM(preco), 1) AS frete_sobre_preco_pct
FROM vw_itens
GROUP BY regiao
ORDER BY frete_sobre_preco_pct DESC;

-- name: entrega_vs_nota
-- Pergunta central: atrasar a entrega derruba a avaliação?
SELECT
    situacao_entrega,
    COUNT(*)                                                        AS pedidos,
    ROUND(AVG(nota_avaliacao), 2)                                   AS nota_media,
    ROUND(AVG(CASE WHEN nota_avaliacao <= 2 THEN 1.0 ELSE 0 END) * 100, 1) AS pct_notas_1_2
FROM fato_pedido
WHERE pedido_valido = 1 AND nota_avaliacao IS NOT NULL
GROUP BY situacao_entrega
ORDER BY nota_media DESC;

-- name: nota_por_faixa_atraso
SELECT
    faixa_atraso,
    COUNT(*)                       AS pedidos,
    ROUND(AVG(nota_avaliacao), 2)  AS nota_media,
    ROUND(AVG(CASE WHEN nota_avaliacao <= 2 THEN 1.0 ELSE 0 END) * 100, 1) AS pct_notas_1_2
FROM fato_pedido
WHERE pedido_valido = 1 AND nota_avaliacao IS NOT NULL
GROUP BY faixa_atraso, faixa_atraso_ordem
ORDER BY faixa_atraso_ordem;

-- name: atraso_por_estado
-- Estados com pelo menos 500 entregas
SELECT
    c.estado,
    COUNT(*)                                                         AS entregas,
    ROUND(AVG(p.dias_entrega), 1)                                    AS prazo_medio_dias,
    ROUND(AVG(p.situacao_entrega = 'Atrasado') * 100, 1)             AS pct_atrasado,
    ROUND(AVG(p.nota_avaliacao), 2)                                  AS nota_media
FROM fato_pedido p
JOIN dim_cliente c ON c.id_cliente = p.id_cliente
WHERE p.situacao_entrega <> 'Não entregue'
GROUP BY c.estado
HAVING COUNT(*) >= 500
ORDER BY pct_atrasado DESC;

-- name: atraso_mensal
SELECT
    strftime('%Y-%m', data_compra)                           AS ano_mes,
    COUNT(*)                                                 AS entregas,
    ROUND(AVG(situacao_entrega = 'Atrasado') * 100, 1)       AS pct_atrasado,
    ROUND(AVG(dias_entrega), 1)                              AS prazo_medio_dias
FROM fato_pedido
WHERE situacao_entrega <> 'Não entregue'
GROUP BY ano_mes
ORDER BY ano_mes;

-- name: recompra
-- Quantos clientes (pessoas) compraram mais de uma vez no período
WITH por_cliente AS (
    SELECT id_cliente_unico, COUNT(*) AS n_pedidos
    FROM fato_pedido
    WHERE pedido_valido = 1
    GROUP BY id_cliente_unico
)
SELECT
    CASE WHEN n_pedidos = 1 THEN '1 pedido'
         WHEN n_pedidos = 2 THEN '2 pedidos'
         ELSE '3+ pedidos' END                          AS grupo,
    COUNT(*)                                            AS clientes,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2)  AS pct_clientes
FROM por_cliente
GROUP BY grupo
ORDER BY grupo;

-- name: pagamento
SELECT
    forma_pagamento,
    COUNT(*)                                          AS pedidos,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS pct_pedidos,
    ROUND(AVG(valor_pago), 2)                         AS valor_medio,
    ROUND(AVG(parcelas), 1)                           AS parcelas_media
FROM fato_pedido
WHERE pedido_valido = 1 AND forma_pagamento IS NOT NULL
GROUP BY forma_pagamento
ORDER BY pedidos DESC;
