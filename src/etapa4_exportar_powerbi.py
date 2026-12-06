"""
Etapa 4 - Exportar o modelo estrela do SQLite para o Power BI.

Gera um arquivo Parquet por tabela em powerbi/dados/, mais a dimensão
calendário. O Parquet guarda os tipos (número, data, texto), então o
Power BI não confunde vírgula e ponto decimal por causa do idioma do
Windows. Também é bem mais rápido que CSV ou Excel.
"""
import sqlite3
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
BANCO = RAIZ / "data" / "olist.db"
SAIDA = RAIZ / "powerbi" / "dados"

MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
DATAS = {"fato_pedido": ["data_compra", "data_entrega", "data_estimada"]}


def calendario(inicio, fim) -> pd.DataFrame:
    # vai só até o último dia com dados: assim a comparação com o ano
    # anterior usa o mesmo período nos dois anos (jan-ago)
    d = pd.date_range(inicio, fim, freq="D")
    return pd.DataFrame({
        "data": d,
        "ano": d.year,
        "mes_num": d.month,
        "mes": [MESES[m - 1] for m in d.month],
        "ano_mes": d.strftime("%Y-%m"),
        "trimestre": "T" + d.quarter.astype(str),
    })


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(BANCO) as con:
        for tabela in ["dim_cliente", "dim_produto", "dim_vendedor", "fato_pedido", "fato_item"]:
            df = pd.read_sql(f"SELECT * FROM {tabela}", con, parse_dates=DATAS.get(tabela))
            if tabela == "fato_pedido":
                for c in ["dias_entrega", "dias_atraso", "nota_avaliacao", "parcelas",
                          "faixa_atraso_ordem"]:
                    df[c] = df[c].astype("Int64")
                df["pedido_valido"] = df.pedido_valido.astype(bool)
                inicio, fim = df.data_compra.min(), df.data_compra.max()
            df.to_parquet(SAIDA / f"{tabela}.parquet", index=False)
            print(f"  {tabela:<14} {len(df):>7,} linhas")
    cal = calendario(f"{inicio.year}-01-01", fim)
    cal.to_parquet(SAIDA / "dim_calendario.parquet", index=False)
    print(f"  dim_calendario {len(cal):>7,} linhas")
    print(f"  Arquivos em {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
