"""
Etapa 3 - Análise (SQL + Python + estatística).

1. Executa cada consulta de sql/02_consultas_analise.sql e salva o
   resultado em reports/resultados_sql/.
2. Testa estatisticamente se o atraso na entrega afeta a nota do
   cliente (Mann-Whitney e correlação de Spearman).
3. Gera os gráficos (matplotlib) em reports/graficos/.
4. Escreve o relatório com as conclusões em reports/relatorio.md.
"""
import re
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
from scipy import stats

RAIZ = Path(__file__).resolve().parents[1]
BANCO = RAIZ / "data" / "olist.db"
CONSULTAS = RAIZ / "sql" / "02_consultas_analise.sql"
PASTA_REL = RAIZ / "reports"
PASTA_GRAF = PASTA_REL / "graficos"
PASTA_RES = PASTA_REL / "resultados_sql"

# paleta: uma cor principal, uma de destaque e cinza para contexto
AZUL, LARANJA, CINZA = "#257de0", "#f47230", "#b5b5b5"
TEXTO, TEXTO2 = "#191919", "#666666"
plt.rcParams.update({
    "figure.dpi": 120, "font.size": 10, "text.color": TEXTO,
    "axes.labelcolor": TEXTO2, "xtick.color": TEXTO2, "ytick.color": TEXTO2,
    "axes.edgecolor": "#cccccc", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.8,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.axisbelow": True,
})


# ------------------------------------------------------------------ formatação

def br(v: float, casas: int = 0) -> str:
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def reais(v: float, casas: int = 0) -> str:
    return f"R$ {br(v, casas)}"


def milhoes(v: float) -> str:
    return f"R$ {br(v / 1e6, 1)} mi"


def p_txt(p: float) -> str:
    return "p < 0,001" if p < 0.001 else f"p = {br(p, 3)}"


def eixo_mil(v, _):
    return f"R$ {br(v / 1000)} mil"


def eixo_pct(v, _):
    return f"{br(v)}%"


# ------------------------------------------------------------------ SQL

def carregar_consultas() -> dict[str, str]:
    texto = CONSULTAS.read_text(encoding="utf-8")
    partes = re.split(r"^-- name:\s*(\w+)\s*$", texto, flags=re.M)
    return {partes[i]: partes[i + 1].strip() for i in range(1, len(partes), 2)}


# ------------------------------------------------------------------ estatística

def teste_atraso_nota(con) -> dict:
    df = pd.read_sql_query("""
        SELECT situacao_entrega, dias_atraso, nota_avaliacao
        FROM fato_pedido
        WHERE situacao_entrega IN ('No prazo', 'Atrasado') AND nota_avaliacao IS NOT NULL
    """, con)
    no_prazo = df.loc[df.situacao_entrega == "No prazo", "nota_avaliacao"]
    atrasado = df.loc[df.situacao_entrega == "Atrasado", "nota_avaliacao"]
    u, p_mw = stats.mannwhitneyu(no_prazo, atrasado, alternative="greater")
    # tamanho de efeito: probabilidade de um pedido no prazo ter nota maior (r rank-biserial)
    r_rb = 2 * u / (len(no_prazo) * len(atrasado)) - 1
    rho, p_sp = stats.spearmanr(df.dias_atraso, df.nota_avaliacao)
    return {"n_no_prazo": len(no_prazo), "n_atrasado": len(atrasado),
            "media_no_prazo": no_prazo.mean(), "media_atrasado": atrasado.mean(),
            "p_mannwhitney": p_mw, "r_rank_biserial": r_rb, "spearman_rho": rho, "p_spearman": p_sp}


# ------------------------------------------------------------------ gráficos

def salvar(fig, nome) -> Path:
    caminho = PASTA_GRAF / f"{nome}.png"
    fig.tight_layout()
    fig.savefig(caminho, facecolor="white")
    plt.close(fig)
    return caminho


def graficos(r: dict[str, pd.DataFrame]) -> list[Path]:
    arquivos = []

    # 1. receita mensal, com destaque para a Black Friday
    df = r["receita_mensal"]
    fig, ax = plt.subplots(figsize=(10, 4))
    x = range(len(df))
    ax.plot(x, df.receita, color=AZUL, lw=2, marker="o", ms=4)
    i_pico = df.receita.idxmax()
    ax.annotate(f"Black Friday\n{df.ano_mes[i_pico]}: {milhoes(df.receita[i_pico])}",
                (i_pico, df.receita[i_pico]), xytext=(-110, -10), textcoords="offset points",
                fontsize=9, color=TEXTO2, arrowprops={"arrowstyle": "-", "color": TEXTO2})
    ax.set_xticks(list(x), df.ano_mes, rotation=60)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(eixo_mil))
    ax.set_ylim(0)
    ax.set_title("Receita mensal (jan/2017 – ago/2018)")
    arquivos.append(salvar(fig, "01_receita_mensal"))

    # 2. top categorias (Pareto)
    df = r["top_categorias"].head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh(df.categoria, df.receita, color=AZUL, height=0.65)
    for y, (v, p) in enumerate(zip(df.receita, df.participacao_pct)):
        ax.text(v, y, f"  {br(p, 1)}%", va="center", fontsize=9, color=TEXTO2)
    ax.xaxis.set_major_locator(mticker.MultipleLocator(400_000))
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(eixo_mil))
    ax.set_xlim(0, df.receita.max() * 1.15)
    ax.grid(axis="y", visible=False)
    acum = r["top_categorias"].acumulado_pct.iloc[9]
    ax.set_title(f"Top 10 categorias = {br(acum, 1)}% da receita")
    arquivos.append(salvar(fig, "02_top_categorias"))

    # 3. nota média por faixa de atraso (pergunta central)
    df = r["nota_por_faixa_atraso"]
    cores = [LARANJA if "Atraso" in f else CINZA if f == "Não entregue" else AZUL
             for f in df.faixa_atraso]
    fig, ax = plt.subplots(figsize=(9, 4))
    rotulos = df.faixa_atraso.str.replace(" ", "\n", n=1)
    ax.bar(rotulos, df.nota_media, color=cores, width=0.6)
    for i, v in enumerate(df.nota_media):
        ax.text(i, v + 0.05, br(v, 2), ha="center", fontsize=9)
    ax.set_ylim(0, 5)
    ax.set_ylabel("Nota média (1 a 5)")
    ax.grid(axis="x", visible=False)
    ax.set_title("Nota do cliente despenca quando a entrega atrasa")
    arquivos.append(salvar(fig, "03_nota_por_atraso"))

    # 4. % de entregas atrasadas por estado
    df = r["atraso_por_estado"].sort_values("pct_atrasado")
    media = 100 - r["kpis_gerais"].pct_no_prazo.iloc[0]
    cores = [LARANJA if v > media else CINZA for v in df.pct_atrasado]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(df.estado, df.pct_atrasado, color=cores, height=0.65)
    ax.axvline(media, color=TEXTO2, lw=1, ls="--")
    ax.xaxis.set_major_locator(mticker.MultipleLocator(2))
    ax.text(media, len(df) - 0.4, f" média {br(media, 1)}%", fontsize=9, color=TEXTO2)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(eixo_pct))
    ax.grid(axis="y", visible=False)
    ax.set_title("% de entregas atrasadas por estado (≥ 500 entregas)")
    arquivos.append(salvar(fig, "04_atraso_por_estado"))

    # 5. % de atraso por mês
    df = r["atraso_mensal"]
    fig, ax = plt.subplots(figsize=(10, 3.8))
    x = range(len(df))
    ax.plot(x, df.pct_atrasado, color=LARANJA, lw=2, marker="o", ms=4)
    ax.set_xticks(list(x), df.ano_mes, rotation=60)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(eixo_pct))
    ax.set_ylim(0)
    ax.set_title("% de entregas atrasadas por mês da compra")
    arquivos.append(salvar(fig, "05_atraso_mensal"))

    # 6. peso do frete por região
    df = r["frete_por_regiao"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.barh(df.regiao, df.frete_sobre_preco_pct, color=AZUL, height=0.6)
    for y, v in enumerate(df.frete_sobre_preco_pct):
        ax.text(v, y, f"  {br(v, 1)}%", va="center", fontsize=9)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(eixo_pct))
    ax.set_xlim(0, df.frete_sobre_preco_pct.max() * 1.18)
    ax.grid(axis="y", visible=False)
    ax.set_title("Frete como % do valor dos produtos, por região")
    arquivos.append(salvar(fig, "06_frete_por_regiao"))
    return arquivos


# ------------------------------------------------------------------ relatório

def escrever_relatorio(r: dict[str, pd.DataFrame], t: dict, arquivos: list[Path]) -> Path:
    k = r["kpis_gerais"].iloc[0]
    cresc = r["crescimento_jan_ago"].iloc[-1]
    cat = r["top_categorias"]
    est = r["receita_por_estado"]
    ent = r["entrega_vs_nota"].set_index("situacao_entrega")
    faixa = r["nota_por_faixa_atraso"].set_index("faixa_atraso")
    atr_est = r["atraso_por_estado"]
    atr_mes = r["atraso_mensal"]
    pior_mes = atr_mes.loc[atr_mes.pct_atrasado.idxmax()]
    frete = r["frete_por_regiao"].set_index("regiao")
    rec = r["recompra"].set_index("grupo")
    recompra = 100 - rec.loc["1 pedido", "pct_clientes"]
    pag = r["pagamento"].set_index("forma_pagamento")
    sp_top3 = est.head(3).participacao_pct.sum()

    L = [
        "# Análise de vendas, entregas e satisfação — E-commerce Olist",
        "",
        "> Projeto desenvolvido com auxílio de Inteligência Artificial (Claude, da Anthropic). "
        "Veja a seção *Uso de I.A.* no README.",
        "",
        "**Período analisado:** jan/2017 a ago/2018 · **Fonte:** Brazilian E-Commerce Public "
        "Dataset by Olist (Kaggle) · Receita = valor dos produtos, sem frete, de pedidos não "
        "cancelados.",
        "",
        "## Indicadores principais",
        "",
        "| Indicador | Valor |",
        "|---|---|",
        f"| Receita | {reais(k.receita)} |",
        f"| Pedidos | {br(k.pedidos)} |",
        f"| Clientes (pessoas) | {br(k.clientes)} |",
        f"| Ticket médio | {reais(k.ticket_medio, 2)} |",
        f"| Nota média de avaliação | {br(k.nota_media, 2)} de 5 |",
        f"| Entregas no prazo | {br(k.pct_no_prazo, 1)}% |",
        "",
        "## Principais descobertas",
        "",
        f"1. **Crescimento forte.** De jan a ago, a receita cresceu {br(cresc.cresc_receita_pct, 1)}% "
        f"de 2017 para 2018, e os pedidos {br(cresc.cresc_pedidos_pct, 1)}%. O maior mês foi nov/2017 "
        "(Black Friday).",
        f"2. **Atraso derruba a satisfação.** Pedidos entregues no prazo têm nota média "
        f"{br(ent.loc['No prazo', 'nota_media'], 2)}. Os atrasados, {br(ent.loc['Atrasado', 'nota_media'], 2)}. "
        f"Com atraso de 8 a 14 dias, {br(faixa.loc['Atraso 8-14 dias', 'pct_notas_1_2'], 0)}% das notas "
        f"são 1 ou 2, contra {br(ent.loc['No prazo', 'pct_notas_1_2'], 0)}% nas entregas no prazo. "
        f"A diferença é estatisticamente significativa (Mann-Whitney, p < 0,001; "
        f"r = {br(t['r_rank_biserial'], 2)}, efeito grande).",
        f"3. **Atrasos concentrados no tempo e no espaço.** Em {pior_mes.ano_mes}, "
        f"{br(pior_mes.pct_atrasado, 1)}% das entregas atrasaram, contra {br(100 - k.pct_no_prazo, 1)}% "
        f"na média. Por estado, {atr_est.iloc[0].estado} ({br(atr_est.iloc[0].pct_atrasado, 1)}%) e "
        f"{atr_est.iloc[1].estado} ({br(atr_est.iloc[1].pct_atrasado, 1)}%) lideram. "
        f"SP tem só {br(atr_est.set_index('estado').loc['SP', 'pct_atrasado'], 1)}%.",
        f"4. **Vendas concentradas.** SP, RJ e MG somam {br(sp_top3, 1)}% da receita. "
        f"As 10 maiores categorias somam {br(cat.acumulado_pct.iloc[9], 1)}%, lideradas por "
        f"{cat.categoria.iloc[0]} e {cat.categoria.iloc[1]}.",
        f"5. **O frete pesa mais longe do Sudeste.** No Norte, o frete equivale a "
        f"{br(frete.loc['Norte', 'frete_sobre_preco_pct'], 1)}% do valor dos produtos. "
        f"No Sudeste, {br(frete.loc['Sudeste', 'frete_sobre_preco_pct'], 1)}%.",
        f"6. **Quase ninguém volta a comprar.** Só {br(recompra, 1)}% dos clientes fizeram mais de "
        "um pedido no período.",
        f"7. **Cartão de crédito domina.** É usado em {br(pag.loc['Cartão de crédito', 'pct_pedidos'], 1)}% "
        f"dos pedidos, com média de {br(pag.loc['Cartão de crédito', 'parcelas_media'], 1)} parcelas. "
        f"O boleto vem em seguida, com {br(pag.loc['Boleto', 'pct_pedidos'], 1)}%.",
        "",
        "## Recomendações",
        "",
        "- **Prometer prazos realistas e monitorar atrasos.** O atraso é o fator mais ligado a "
        "notas ruins. Avisar o cliente antes de o prazo estourar pode reduzir o impacto.",
        f"- **Reforçar a logística no Nordeste e no Norte** ({atr_est.iloc[0].estado}, "
        f"{atr_est.iloc[1].estado}, {atr_est.iloc[2].estado}). Lá o atraso é maior e o frete pesa mais. "
        "Centros de distribuição ou transportadoras regionais podem ajudar.",
        "- **Planejar a capacidade para picos.** A Black Friday e fev–mar/2018 tiveram "
        "picos de atraso.",
        "- **Criar ações de recompra** (cupom pós-entrega, e-mail, programa de fidelidade). "
        "Com 97% de clientes de um único pedido, há espaço grande para crescer.",
        "",
        "## Teste estatístico — atraso x nota",
        "",
        "| | No prazo | Atrasado |",
        "|---|---|---|",
        f"| Pedidos avaliados | {br(t['n_no_prazo'])} | {br(t['n_atrasado'])} |",
        f"| Nota média | {br(t['media_no_prazo'], 2)} | {br(t['media_atrasado'], 2)} |",
        "",
        f"- **Mann-Whitney U** (H1: notas no prazo > notas atrasadas): {p_txt(t['p_mannwhitney'])}. "
        f"Correlação rank-biserial r = {br(t['r_rank_biserial'], 2)} (efeito grande).",
        f"- **Spearman** entre dias de atraso e nota: ρ = {br(t['spearman_rho'], 3)} "
        f"({p_txt(t['p_spearman'])}). A correlação é fraca na base toda, porque a maioria "
        "das entregas chega antes do prazo e quase não muda a nota. O efeito forte aparece "
        "quando o prazo é ultrapassado (gráfico 3).",
        "- Usamos testes não paramétricos porque a nota é ordinal (1 a 5) e não segue "
        "distribuição normal. Correlação não prova causa, mas o efeito é consistente e grande.",
        "",
        "## Limitações",
        "",
        "- A base cobre uma parte das vendas de um marketplace entre 2017 e 2018. Os padrões "
        "podem ter mudado desde então.",
        "- O crescimento de 2017 para 2018 reflete também a expansão da própria Olist nessa fase. "
        "Não deve ser lido como crescimento de mercado.",
        "- Os dados foram anonimizados pela Olist, então a recompra pode estar subestimada. "
        "Se um mesmo cliente aparecer com identificadores diferentes, não há como juntá-lo.",
        "- A nota é dada só por quem respondeu à avaliação. Pedidos sem avaliação ficaram "
        "fora do teste.",
        "",
        "## Gráficos",
        "",
    ]
    L += [f"![{a.stem}](graficos/{a.name})" for a in arquivos]
    caminho = PASTA_REL / "relatorio.md"
    caminho.write_text("\n".join(L) + "\n", encoding="utf-8")
    return caminho


def main():
    for p in (PASTA_GRAF, PASTA_RES):
        p.mkdir(parents=True, exist_ok=True)

    resultados = {}
    with sqlite3.connect(BANCO) as con:
        for nome, sql in carregar_consultas().items():
            df = pd.read_sql_query(sql, con)
            df.to_csv(PASTA_RES / f"{nome}.csv", index=False, encoding="utf-8-sig")
            resultados[nome] = df
            print(f"  consulta {nome:<24} {len(df):>3} linhas")
        teste = teste_atraso_nota(con)

    print(f"\n  Teste atraso x nota: Mann-Whitney p={teste['p_mannwhitney']:.1e}, "
          f"r={teste['r_rank_biserial']:.2f}, Spearman rho={teste['spearman_rho']:.3f}")
    arquivos = graficos(resultados)
    rel = escrever_relatorio(resultados, teste, arquivos)
    print(f"  {len(arquivos)} gráficos em {PASTA_GRAF.relative_to(RAIZ)}")
    print(f"  Relatório: {rel.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
