-- =============================================================
-- Schema do banco (SQLite) - modelo estrela
--   dimensões : dim_cliente, dim_produto, dim_vendedor
--   fatos     : fato_pedido (1 linha por pedido)
--               fato_item   (1 linha por item do pedido)
-- =============================================================

DROP VIEW  IF EXISTS vw_itens;
DROP TABLE IF EXISTS fato_item;
DROP TABLE IF EXISTS fato_pedido;
DROP TABLE IF EXISTS dim_vendedor;
DROP TABLE IF EXISTS dim_produto;
DROP TABLE IF EXISTS dim_cliente;

CREATE TABLE dim_cliente (
    id_cliente        TEXT PRIMARY KEY,   -- customer_id (um por pedido na Olist)
    id_cliente_unico  TEXT NOT NULL,      -- customer_unique_id (a pessoa)
    cidade            TEXT NOT NULL,
    estado            TEXT NOT NULL,
    regiao            TEXT NOT NULL
);

CREATE TABLE dim_produto (
    id_produto        TEXT PRIMARY KEY,
    categoria         TEXT NOT NULL,
    categoria_grupo   TEXT NOT NULL,      -- top 10 categorias por receita, o resto = "Outras"
    peso_g            REAL
);

CREATE TABLE dim_vendedor (
    id_vendedor       TEXT PRIMARY KEY,
    cidade            TEXT NOT NULL,
    estado            TEXT NOT NULL
);

CREATE TABLE fato_pedido (
    id_pedido          TEXT PRIMARY KEY,
    id_cliente         TEXT NOT NULL REFERENCES dim_cliente(id_cliente),
    id_cliente_unico   TEXT NOT NULL,
    status             TEXT NOT NULL,
    pedido_valido      INTEGER NOT NULL,  -- 0 = cancelado ou indisponível
    data_compra        DATE NOT NULL,
    data_entrega       DATE,              -- entrega ao cliente
    data_estimada      DATE,              -- prazo prometido na compra
    dias_entrega       INTEGER,           -- compra -> entrega
    dias_atraso        INTEGER,           -- entrega - prazo (>0 = atrasou)
    situacao_entrega   TEXT NOT NULL,     -- No prazo | Atrasado | Não entregue
    faixa_atraso       TEXT NOT NULL,     -- Adiantado ... Atraso 15+ dias | Não entregue
    faixa_atraso_ordem INTEGER NOT NULL,
    nota_avaliacao     INTEGER,           -- 1 a 5
    valor_pago         REAL,
    forma_pagamento    TEXT,
    parcelas           INTEGER
);

CREATE TABLE fato_item (
    id_pedido     TEXT NOT NULL REFERENCES fato_pedido(id_pedido),
    numero_item   INTEGER NOT NULL,
    id_produto    TEXT NOT NULL REFERENCES dim_produto(id_produto),
    id_vendedor   TEXT NOT NULL REFERENCES dim_vendedor(id_vendedor),
    preco         REAL NOT NULL,
    frete         REAL NOT NULL,
    PRIMARY KEY (id_pedido, numero_item)
);

CREATE INDEX ix_pedido_data    ON fato_pedido(data_compra);
CREATE INDEX ix_pedido_cliente ON fato_pedido(id_cliente_unico);
CREATE INDEX ix_item_produto   ON fato_item(id_produto);
CREATE INDEX ix_item_vendedor  ON fato_item(id_vendedor);

-- View com itens + dados do pedido, cliente e produto (só pedidos válidos)
CREATE VIEW vw_itens AS
SELECT
    i.id_pedido,
    p.data_compra,
    strftime('%Y', p.data_compra)    AS ano,
    strftime('%Y-%m', p.data_compra) AS ano_mes,
    p.id_cliente_unico,
    c.estado,
    c.regiao,
    pr.categoria,
    i.id_vendedor,
    i.preco,
    i.frete
FROM fato_item   i
JOIN fato_pedido p  ON p.id_pedido   = i.id_pedido
JOIN dim_cliente c  ON c.id_cliente  = p.id_cliente
JOIN dim_produto pr ON pr.id_produto = i.id_produto
WHERE p.pedido_valido = 1;
