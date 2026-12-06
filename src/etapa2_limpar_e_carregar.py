"""
Etapa 2 - Limpeza e transformação (pandas) + carga no SQLite.

Lê os CSVs da Olist em data/raw/, aplica as regras de limpeza abaixo,
cria as tabelas com sql/01_schema.sql e grava em data/olist.db.
As decisões de limpeza ficam registradas em reports/qualidade_dados.md.

Regras principais
- Período: só meses completos, de jan/2017 a ago/2018. 2016 tem poucos
  pedidos e set-out/2018 estão incompletos na base.
- Pedido válido: tudo que não foi cancelado nem ficou indisponível.
- Avaliações: alguns pedidos têm mais de uma; fica a mais recente.
- Pagamento: soma dos pagamentos do pedido; a forma de pagamento é a de
  maior valor.
- Entrega: atraso = data de entrega - prazo prometido (em dias).
- Categorias: nome em português legível ("cama_mesa_banho" -> "Cama mesa
  banho"); produto sem categoria vira "Sem categoria".
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
BANCO = RAIZ / "data" / "olist.db"
SCHEMA = RAIZ / "sql" / "01_schema.sql"
RELATORIO_QUALIDADE = RAIZ / "reports" / "qualidade_dados.md"

INICIO, FIM = "2017-01-01", "2018-09-01"  # FIM exclusivo

REGIOES = {
    "Norte": ["AC", "AP", "AM", "PA", "RO", "RR", "TO"],
    "Nordeste": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "Centro-Oeste": ["DF", "GO", "MT", "MS"],
    "Sudeste": ["ES", "MG", "RJ", "SP"],
    "Sul": ["PR", "RS", "SC"],
}
UF_REGIAO = {uf: r for r, ufs in REGIOES.items() for uf in ufs}

STATUS = {
    "delivered": "entregue", "shipped": "enviado", "canceled": "cancelado",
    "unavailable": "indisponível", "invoiced": "faturado",
    "processing": "em processamento", "created": "criado", "approved": "aprovado",
}
PAGAMENTOS = {
    "credit_card": "Cartão de crédito", "boleto": "Boleto", "voucher": "Voucher",
    "debit_card": "Cartão de débito", "not_defined": "Não definido",
}
FAIXAS_ATRASO = [  # (limite superior de dias_atraso, rótulo)
    (-8, "Adiantado 8+ dias"), (-1, "Adiantado 1-7 dias"), (0, "No dia"),
    (7, "Atraso 1-7 dias"), (14, "Atraso 8-14 dias"), (np.inf, "Atraso 15+ dias"),
]

log: list[str] = []


def registrar(msg: str) -> None:
    log.append(f"- {msg}")
    print(f"  {msg}")


def ler(nome: str, **kw) -> pd.DataFrame:
    return pd.read_csv(RAW / f"olist_{nome}_dataset.csv", **kw)


# a base vem sem acentos; corrige os nomes das categorias mais relevantes
NOMES_CATEGORIA = {
    "beleza_saude": "Beleza e saúde", "relogios_presentes": "Relógios e presentes",
    "cama_mesa_banho": "Cama, mesa e banho", "esporte_lazer": "Esporte e lazer",
    "informatica_acessorios": "Informática e acessórios", "moveis_decoracao": "Móveis e decoração",
    "utilidades_domesticas": "Utilidades domésticas", "cool_stuff": "Cool stuff",
    "automotivo": "Automotivo", "ferramentas_jardim": "Ferramentas e jardim",
    "brinquedos": "Brinquedos", "bebes": "Bebês", "perfumaria": "Perfumaria",
    "telefonia": "Telefonia", "moveis_escritorio": "Móveis de escritório",
    "eletronicos": "Eletrônicos", "papelaria": "Papelaria", "pet_shop": "Pet shop",
    "eletroportateis": "Eletroportáteis", "instrumentos_musicais": "Instrumentos musicais",
    "construcao_ferramentas_construcao": "Construção e ferramentas",
    "eletrodomesticos": "Eletrodomésticos", "fashion_bolsas_e_acessorios": "Bolsas e acessórios",
    "consoles_games": "Consoles e games", "malas_acessorios": "Malas e acessórios",
}


def nome_categoria(s: pd.Series) -> pd.Series:
    legivel = s.str.replace("_", " ").str.strip().str.capitalize()
    return s.map(NOMES_CATEGORIA).fillna(legivel).fillna("Sem categoria")


def preparar_pedidos() -> pd.DataFrame:
    datas = ["order_purchase_timestamp", "order_delivered_customer_date",
             "order_estimated_delivery_date"]
    p = ler("orders", parse_dates=datas)
    total = len(p)
    p = p[(p.order_purchase_timestamp >= INICIO) & (p.order_purchase_timestamp < FIM)].copy()
    registrar(f"Pedidos: {total:,} na base; {total - len(p):,} fora do período "
              f"jan/2017-ago/2018 removidos -> {len(p):,}")

    p["status"] = p.order_status.map(STATUS)
    p["pedido_valido"] = (~p.status.isin(["cancelado", "indisponível"])).astype(int)
    registrar(f"Pedidos cancelados/indisponíveis (fora das métricas de venda): "
              f"{(p.pedido_valido == 0).sum():,}")

    compra = p.order_purchase_timestamp.dt.normalize()
    entrega = p.order_delivered_customer_date.dt.normalize()
    estimada = p.order_estimated_delivery_date.dt.normalize()
    # pedido marcado como entregue mas sem data de entrega -> trata como não entregue
    sem_data = (p.status == "entregue") & entrega.isna()
    registrar(f"Pedidos 'entregue' sem data de entrega (tratados como não entregues): {sem_data.sum()}")

    p["dias_entrega"] = (entrega - compra).dt.days
    p["dias_atraso"] = (entrega - estimada).dt.days
    entregue = p.dias_atraso.notna() & (p.status == "entregue")
    p["situacao_entrega"] = np.select(
        [entregue & (p.dias_atraso <= 0), entregue & (p.dias_atraso > 0)],
        ["No prazo", "Atrasado"], "Não entregue")
    p.loc[~entregue, ["dias_entrega", "dias_atraso"]] = np.nan

    limites = [-np.inf] + [lim for lim, _ in FAIXAS_ATRASO]
    p["faixa_atraso"] = pd.cut(p.dias_atraso, bins=limites,
                               labels=[r for _, r in FAIXAS_ATRASO]).astype("string")
    p["faixa_atraso_ordem"] = pd.cut(p.dias_atraso, bins=limites,
                                     labels=range(1, len(FAIXAS_ATRASO) + 1)).astype("Int64")
    p["faixa_atraso"] = p.faixa_atraso.fillna("Não entregue")
    p["faixa_atraso_ordem"] = p.faixa_atraso_ordem.fillna(len(FAIXAS_ATRASO) + 1)

    p["data_compra"] = compra.dt.date
    p["data_entrega"] = entrega.dt.date
    p["data_estimada"] = estimada.dt.date
    return p


def preparar_avaliacoes() -> pd.DataFrame:
    r = ler("order_reviews", parse_dates=["review_answer_timestamp"])
    duplicados = r.order_id.duplicated().sum()
    r = r.sort_values("review_answer_timestamp").drop_duplicates("order_id", keep="last")
    registrar(f"Avaliações: {duplicados} avaliações extras do mesmo pedido descartadas "
              "(mantida a mais recente)")
    return r[["order_id", "review_score"]].rename(columns={"review_score": "nota_avaliacao"})


def preparar_pagamentos() -> pd.DataFrame:
    pg = ler("order_payments")
    principal = (pg.sort_values("payment_value", ascending=False)
                   .drop_duplicates("order_id")[["order_id", "payment_type"]])
    agg = pg.groupby("order_id").agg(valor_pago=("payment_value", "sum"),
                                     parcelas=("payment_installments", "max")).reset_index()
    agg = agg.merge(principal, on="order_id")
    agg["forma_pagamento"] = agg.payment_type.map(PAGAMENTOS)
    return agg.drop(columns="payment_type")


def main():
    pedidos = preparar_pedidos()
    pedidos = (pedidos.merge(preparar_avaliacoes(), on="order_id", how="left")
                      .merge(preparar_pagamentos(), on="order_id", how="left"))
    registrar(f"Pedidos sem avaliação: {pedidos.nota_avaliacao.isna().sum():,} | "
              f"sem pagamento registrado: {pedidos.valor_pago.isna().sum()}")

    clientes = ler("customers")
    clientes = clientes[clientes.customer_id.isin(pedidos.customer_id)].copy()
    clientes["regiao"] = clientes.customer_state.map(UF_REGIAO)
    clientes["customer_city"] = clientes.customer_city.str.title()
    pedidos = pedidos.merge(clientes[["customer_id", "customer_unique_id"]], on="customer_id")

    itens = ler("order_items")
    itens = itens[itens.order_id.isin(pedidos.order_id)]
    registrar(f"Itens de pedido no período: {len(itens):,}")

    produtos = ler("products")
    produtos = produtos[produtos.product_id.isin(itens.product_id)].copy()
    registrar(f"Produtos sem categoria (viraram 'Sem categoria'): "
              f"{produtos.product_category_name.isna().sum()} de {len(produtos):,}")
    produtos["categoria"] = nome_categoria(produtos.product_category_name)

    # top 10 categorias por receita (pedidos válidos); as demais = "Outras"
    validos = pedidos.loc[pedidos.pedido_valido == 1, "order_id"]
    receita_cat = (itens[itens.order_id.isin(validos)]
                   .merge(produtos[["product_id", "categoria"]], on="product_id")
                   .groupby("categoria").price.sum().nlargest(10))
    produtos["categoria_grupo"] = produtos.categoria.where(
        produtos.categoria.isin(receita_cat.index), "Outras")

    vendedores = ler("sellers")
    vendedores = vendedores[vendedores.seller_id.isin(itens.seller_id)].copy()
    vendedores["seller_city"] = vendedores.seller_city.str.title()

    tabelas = {
        "dim_cliente": clientes.rename(columns={
            "customer_id": "id_cliente", "customer_unique_id": "id_cliente_unico",
            "customer_city": "cidade", "customer_state": "estado"})[
            ["id_cliente", "id_cliente_unico", "cidade", "estado", "regiao"]],
        "dim_produto": produtos.rename(columns={"product_id": "id_produto",
                                                "product_weight_g": "peso_g"})[
            ["id_produto", "categoria", "categoria_grupo", "peso_g"]],
        "dim_vendedor": vendedores.rename(columns={
            "seller_id": "id_vendedor", "seller_city": "cidade", "seller_state": "estado"})[
            ["id_vendedor", "cidade", "estado"]],
        "fato_pedido": pedidos.rename(columns={
            "order_id": "id_pedido", "customer_id": "id_cliente",
            "customer_unique_id": "id_cliente_unico"})[
            ["id_pedido", "id_cliente", "id_cliente_unico", "status", "pedido_valido",
             "data_compra", "data_entrega", "data_estimada", "dias_entrega", "dias_atraso",
             "situacao_entrega", "faixa_atraso", "faixa_atraso_ordem", "nota_avaliacao",
             "valor_pago", "forma_pagamento", "parcelas"]],
        "fato_item": itens.rename(columns={
            "order_id": "id_pedido", "order_item_id": "numero_item", "product_id": "id_produto",
            "seller_id": "id_vendedor", "price": "preco", "freight_value": "frete"})[
            ["id_pedido", "numero_item", "id_produto", "id_vendedor", "preco", "frete"]],
    }

    BANCO.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(BANCO) as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        for nome, df in tabelas.items():
            df.to_sql(nome, con, if_exists="append", index=False)
            n = con.execute(f"SELECT COUNT(*) FROM {nome}").fetchone()[0]
            print(f"  {nome:<13} {n:>7,} linhas carregadas")
    print(f"  Banco: {BANCO.relative_to(RAIZ)}")

    RELATORIO_QUALIDADE.parent.mkdir(parents=True, exist_ok=True)
    RELATORIO_QUALIDADE.write_text(
        "# Qualidade dos dados e decisões de limpeza\n\n" + "\n".join(log) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
