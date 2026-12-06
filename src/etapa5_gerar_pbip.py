"""
Etapa 5 - Gerar o dashboard do Power BI como projeto PBIP (arquivos de texto).

Cria powerbi/dashboard_olist.pbip com:
  - dashboard_olist.SemanticModel : tabelas (Power Query lendo os Parquet),
    relacionamentos, tabela de datas e medidas DAX (formato TMDL)
  - dashboard_olist.Report        : 3 páginas com os visuais (formato PBIR)
e grava as medidas também em powerbi/medidas_dax.dax para consulta.

Para usar: abra o .pbip no Power BI Desktop e clique em "Atualizar".
"""
import json
import shutil
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "powerbi"
DADOS = PASTA / "dados"
NOME = "dashboard_olist"
SM = PASTA / f"{NOME}.SemanticModel"
RP = PASTA / f"{NOME}.Report"

TEMA = "Fluent2-CY26SU11"  # tema base copiado da instalação do Power BI Desktop
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
TABELAS = ["dim_calendario", "dim_cliente", "dim_produto", "dim_vendedor", "fato_pedido", "fato_item"]
TABELA_MEDIDAS = "fato_pedido"

# ================================================================ modelo (TMDL)

TIPOS = {  # dtype pandas -> (dataType TMDL, tipo M, formatString, summarizeBy)
    "int": ("int64", "Int64.Type", "0", "none"),
    "float": ("double", "type number", "#,0.00", "sum"),
    "bool": ("boolean", "type logical", None, "none"),
    "datetime": ("dateTime", "type date", "dd/MM/yyyy", "none"),
    "str": ("string", "type text", None, "none"),
}

EXTRAS_COLUNA = {
    "dim_calendario.data": ["isKey"],
    "dim_calendario.mes": ["sortByColumn: mes_num"],
    "dim_cliente.estado": ["dataCategory: StateOrProvince"],
    "dim_vendedor.estado": ["dataCategory: StateOrProvince"],
    "fato_pedido.faixa_atraso": ["sortByColumn: faixa_atraso_ordem"],
}

VALIDO = "fato_pedido[pedido_valido] = TRUE()"
# deixa filtros de produto/vendedor (que estão em fato_item) chegarem até fato_pedido
BIDIR = "CROSSFILTER(fato_item[id_pedido], fato_pedido[id_pedido], Both)"
MEDIDAS = {  # nome: (expressão DAX, formato, descrição)
    "Receita": (f"CALCULATE(SUM(fato_item[preco]), {VALIDO})", "\\R$ #,0",
                "Valor dos produtos (sem frete) de pedidos não cancelados"),
    "Frete Total": (f"CALCULATE(SUM(fato_item[frete]), {VALIDO})", "\\R$ #,0", "Soma do frete"),
    "Frete % do Preço": ("DIVIDE([Frete Total], [Receita])", "0.0%", "Frete dividido pelo valor dos produtos"),
    "Pedidos": (f"CALCULATE(COUNTROWS(fato_pedido), {VALIDO}, {BIDIR})", "#,0", "Pedidos não cancelados"),
    "Ticket Médio": ("DIVIDE([Receita], [Pedidos])", "\\R$ #,0.00", "Receita por pedido"),
    "Clientes": (f"CALCULATE(DISTINCTCOUNT(fato_pedido[id_cliente_unico]), {VALIDO}, {BIDIR})", "#,0",
                 "Pessoas distintas que compraram"),
    "Nota Média": (f"CALCULATE(AVERAGE(fato_pedido[nota_avaliacao]), {VALIDO}, {BIDIR})", "0.00",
                   "Média das avaliações (1 a 5)"),
    "Entregas": ('CALCULATE(COUNTROWS(fato_pedido), fato_pedido[situacao_entrega] IN {"No prazo", "Atrasado"}, ' + BIDIR + ')',
                 "#,0", "Pedidos entregues com data registrada"),
    "% No Prazo": ('DIVIDE(CALCULATE(COUNTROWS(fato_pedido), fato_pedido[situacao_entrega] = "No prazo", ' + BIDIR + '), [Entregas])',
                   "0.0%", "Entregas feitas até a data prometida"),
    "% Atrasado": ('DIVIDE(CALCULATE(COUNTROWS(fato_pedido), fato_pedido[situacao_entrega] = "Atrasado", ' + BIDIR + '), [Entregas])',
                   "0.0%", "Entregas feitas depois da data prometida"),
    "Prazo Médio (dias)": (f"CALCULATE(AVERAGE(fato_pedido[dias_entrega]), {BIDIR})", "0.0", "Dias entre a compra e a entrega"),
    "% Recompra": (f"DIVIDE(COUNTROWS(FILTER(CALCULATETABLE(VALUES(fato_pedido[id_cliente_unico]), {VALIDO}), "
                   f"CALCULATE(COUNTROWS(fato_pedido), {VALIDO}) > 1)), [Clientes])", "0.0%",
                   "Clientes com mais de um pedido"),
    "Receita Ano Anterior": ("CALCULATE([Receita], SAMEPERIODLASTYEAR(dim_calendario[data]))", "\\R$ #,0",
                             "Receita no mesmo período do ano anterior"),
    "Crescimento % (YoY)": ("VAR ano = MAX(dim_calendario[ano]) RETURN CALCULATE("
                            "DIVIDE([Receita] - [Receita Ano Anterior], [Receita Ano Anterior]), "
                            "dim_calendario[ano] = ano)", "0.0%",
                            "Último ano do filtro x mesmo período do ano anterior"),
}

RELACOES = [  # (lado muitos, lado um)
    ("fato_pedido.data_compra", "dim_calendario.data"),
    ("fato_pedido.id_cliente", "dim_cliente.id_cliente"),
    ("fato_item.id_pedido", "fato_pedido.id_pedido"),
    ("fato_item.id_produto", "dim_produto.id_produto"),
    ("fato_item.id_vendedor", "dim_vendedor.id_vendedor"),
]


def nome_tmdl(n: str) -> str:
    return n if n.replace("_", "").isalnum() and n.isascii() else "'" + n.replace("'", "''") + "'"


def tipo_base(dtype: str) -> str:
    d = dtype.lower()
    for chave in ("datetime", "bool", "float", "int"):
        if d.startswith(chave):
            return chave
    return "str"


def tabela_tmdl(nome: str, df: pd.DataFrame) -> str:
    L = [f"table {nome}"]
    if nome == "dim_calendario":
        L.append("\tdataCategory: Time")
    L.append("")
    if nome == TABELA_MEDIDAS:
        for m, (expr, fmt, desc) in MEDIDAS.items():
            L += [f"\t/// {desc}", f"\tmeasure {nome_tmdl(m)} = {expr}", f"\t\tformatString: {fmt}", ""]

    tipos_m = []
    for col, dtype in df.dtypes.astype(str).items():
        dt, tm, fmt, summ = TIPOS[tipo_base(dtype)]
        L += [f"\tcolumn {nome_tmdl(col)}", f"\t\tdataType: {dt}"]
        if fmt:
            L.append(f"\t\tformatString: {fmt}")
        L.append(f"\t\tsummarizeBy: {'none' if col.startswith(('id_', 'ano', 'mes', 'faixa', 'numero')) else summ}")
        if col.startswith("id_") or col.endswith("_ordem") or col == "mes_num":
            L.append("\t\tisHidden")
        L += [f"\t\tsourceColumn: {col}"]
        L += [f"\t\t{e}" for e in EXTRAS_COLUNA.get(f"{nome}.{col}", [])] + [""]
        tipos_m.append(f'{{"{col}", {tm}}}')

    arquivo = str(DADOS / f"{nome}.parquet").replace('"', '""')
    m = ["let",
         f'    Fonte = Parquet.Document(File.Contents("{arquivo}")),',
         f"    Tipos = Table.TransformColumnTypes(Fonte, {{{', '.join(tipos_m)}}})",
         "in",
         "    Tipos"]
    L += [f"\tpartition {nome} = m", "\t\tmode: import", "\t\tsource ="]
    L += ["\t\t\t\t" + x for x in m] + [""]
    return "\n".join(L)


def gerar_modelo():
    shutil.rmtree(SM, ignore_errors=True)
    d = SM / "definition"
    (d / "tables").mkdir(parents=True)
    (SM / "definition.pbism").write_text(json.dumps({"version": "4.0", "settings": {}}, indent=2), "utf-8")
    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1567\n", "utf-8")
    model = ["model Model", "\tculture: pt-BR", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
             "\tsourceQueryCulture: pt-BR", "\tdiscourageImplicitMeasures", ""]
    model += [f"ref table {t}" for t in TABELAS] + [""]
    (d / "model.tmdl").write_text("\n".join(model), "utf-8")
    rel = []
    for i, (de, para) in enumerate(RELACOES, 1):
        rel += [f"relationship rel_{i}", f"\tfromColumn: {de}", f"\ttoColumn: {para}", ""]
    (d / "relationships.tmdl").write_text("\n".join(rel), "utf-8")
    for t in TABELAS:
        df = pd.read_parquet(DADOS / f"{t}.parquet")
        (d / "tables" / f"{t}.tmdl").write_text(tabela_tmdl(t, df), "utf-8")


def gerar_arquivo_dax():
    L = ["// Medidas DAX do dashboard (geradas por src/etapa5_gerar_pbip.py)",
         f"// Todas ficam na tabela {TABELA_MEDIDAS}.", ""]
    for m, (expr, fmt, desc) in MEDIDAS.items():
        L += [f"// {desc}  |  formato: {fmt}", f"{m} =", f"    {expr}", ""]
    (PASTA / "medidas_dax.dax").write_text("\n".join(L), "utf-8")


# ================================================================ relatório (PBIR)

def medida(m):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": TABELA_MEDIDAS}}, "Property": m}},
            "queryRef": f"{TABELA_MEDIDAS}.{m}", "nativeQueryRef": m}


def coluna(t, c):
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}},
            "queryRef": f"{t}.{c}", "nativeQueryRef": c}


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


class Pagina:
    def __init__(self):
        self.visuais, self.z = [], 0

    def _add(self, nome, pos, visual):
        x, y, w, h = pos
        self.z += 1
        self.visuais.append((nome, {
            "$schema": f"{SCHEMA}/visualContainer/2.4.0/schema.json", "name": nome,
            "position": {"x": x, "y": y, "z": self.z, "width": w, "height": h, "tabOrder": self.z},
            "visual": visual}))

    def grafico(self, nome, tipo, pos, papeis, titulo=None, ordenar=None, crescente=False, objetos=None,
                rotulos=False):
        v = {"visualType": tipo,
             "query": {"queryState": {p: {"projections": proj} for p, proj in papeis.items()}},
             "drillFilterOtherVisuals": True}
        if ordenar:
            v["query"]["sortDefinition"] = {
                "sort": [{"field": ordenar["field"], "direction": "Ascending" if crescente else "Descending"}],
                "isDefaultSort": True}
        if rotulos:
            objetos = {**(objetos or {}), "labels": [{"properties": {"show": lit("true")}}]}
        if objetos:
            v["objects"] = objetos
        if titulo:
            v["visualContainerObjects"] = {"title": [{"properties": {
                "show": lit("true"), "text": lit(f"'{titulo}'")}}]}
        self._add(nome, pos, v)

    def cartao(self, nome, pos, m):
        self.grafico(nome, "card", pos, {"Values": [medida(m)]})

    def segmentacao(self, nome, pos, t, c):
        self.grafico(nome, "slicer", pos, {"Values": [coluna(t, c)]},
                     objetos={"data": [{"properties": {"mode": lit("'Dropdown'")}}]})

    def texto(self, nome, pos, texto, tamanho="20pt", negrito=True, cor=None):
        estilo = {"fontSize": tamanho}
        if negrito:
            estilo["fontWeight"] = "bold"
        if cor:
            estilo["color"] = cor
        self._add(nome, pos, {"visualType": "textbox", "objects": {"general": [{"properties": {
            "paragraphs": [{"textRuns": [{"value": texto, "textStyle": estilo}]}]}}]}})


RODAPE = ("Fonte: Brazilian E-Commerce Public Dataset by Olist (Kaggle) · jan/2017 a ago/2018 · "
          "Projeto desenvolvido com auxílio de I.A. (Claude, Anthropic)")


def cabecalho(p: Pagina, titulo: str):
    p.texto("titulo", (20, 8, 760, 48), titulo)
    p.segmentacao("seg_ano", (930, 8, 160, 52), "dim_calendario", "ano")
    p.segmentacao("seg_regiao", (1100, 8, 160, 52), "dim_cliente", "regiao")
    p.texto("rodape", (20, 694, 1240, 24), RODAPE, tamanho="9pt", negrito=False, cor="#666666")


def linha_cartoes(p: Pagina, medidas: list[str]):
    larg = (1240 - 10 * (len(medidas) - 1)) / len(medidas)
    for i, m in enumerate(medidas):
        p.cartao(f"kpi_{i}", (20 + i * (larg + 10), 66, larg, 92), m)


def pagina_visao_geral() -> Pagina:
    p = Pagina()
    cabecalho(p, "Vendas — Visão Geral")
    linha_cartoes(p, ["Receita", "Pedidos", "Ticket Médio", "Clientes", "Crescimento % (YoY)"])
    p.grafico("receita_mensal", "lineChart", (20, 168, 820, 260),
              {"Category": [coluna("dim_calendario", "ano_mes")], "Y": [medida("Receita")]},
              "Receita mensal", ordenar=coluna("dim_calendario", "ano_mes"), crescente=True)
    p.grafico("pagamento", "donutChart", (850, 168, 410, 260),
              {"Category": [coluna("fato_pedido", "forma_pagamento")], "Y": [medida("Pedidos")]},
              "Pedidos por forma de pagamento")
    p.grafico("categorias", "clusteredBarChart", (20, 438, 610, 250),
              {"Category": [coluna("dim_produto", "categoria_grupo")], "Y": [medida("Receita")]},
              "Receita por categoria (top 10 + outras)", ordenar=medida("Receita"), rotulos=True)
    p.grafico("estados", "clusteredColumnChart", (640, 438, 620, 250),
              {"Category": [coluna("dim_cliente", "estado")], "Y": [medida("Receita")]},
              "Receita por estado do cliente", ordenar=medida("Receita"))
    return p


def pagina_entregas() -> Pagina:
    p = Pagina()
    cabecalho(p, "Entregas e Satisfação")
    linha_cartoes(p, ["% No Prazo", "% Atrasado", "Prazo Médio (dias)", "Nota Média"])
    p.grafico("nota_faixa", "clusteredColumnChart", (20, 168, 620, 260),
              {"Category": [coluna("fato_pedido", "faixa_atraso")], "Y": [medida("Nota Média")]},
              "Nota média por atraso em relação ao prazo prometido",
              ordenar=coluna("fato_pedido", "faixa_atraso"), crescente=True, rotulos=True)
    p.grafico("atraso_mensal", "lineChart", (650, 168, 610, 260),
              {"Category": [coluna("dim_calendario", "ano_mes")], "Y": [medida("% Atrasado")]},
              "% de entregas atrasadas por mês da compra",
              ordenar=coluna("dim_calendario", "ano_mes"), crescente=True)
    p.grafico("atraso_estado", "clusteredColumnChart", (20, 438, 820, 250),
              {"Category": [coluna("dim_cliente", "estado")], "Y": [medida("% Atrasado")]},
              "% de entregas atrasadas por estado do cliente", ordenar=medida("% Atrasado"))
    p.grafico("nota_situacao", "clusteredBarChart", (850, 438, 410, 250),
              {"Category": [coluna("fato_pedido", "situacao_entrega")], "Y": [medida("Nota Média")]},
              "Nota média por situação da entrega", ordenar=medida("Nota Média"), rotulos=True)
    return p


def pagina_clientes() -> Pagina:
    p = Pagina()
    cabecalho(p, "Clientes, Categorias e Frete")
    linha_cartoes(p, ["Clientes", "% Recompra", "Frete Total", "Frete % do Preço"])
    p.grafico("frete_regiao", "clusteredBarChart", (20, 168, 500, 260),
              {"Category": [coluna("dim_cliente", "regiao")], "Y": [medida("Frete % do Preço")]},
              "Frete como % do valor dos produtos", ordenar=medida("Frete % do Preço"), rotulos=True)
    p.grafico("clientes_estado", "clusteredColumnChart", (530, 168, 730, 260),
              {"Category": [coluna("dim_cliente", "estado")], "Y": [medida("Clientes")]},
              "Clientes por estado", ordenar=medida("Clientes"))
    p.grafico("tabela_categorias", "tableEx", (20, 438, 1240, 250),
              {"Values": [coluna("dim_produto", "categoria"), medida("Receita"), medida("Pedidos"),
                          medida("Ticket Médio"), medida("Nota Média"), medida("% Atrasado")]},
              "Desempenho por categoria", ordenar=medida("Receita"))
    return p


def gerar_relatorio():
    shutil.rmtree(RP, ignore_errors=True)
    d = RP / "definition"
    tema = RP / "StaticResources" / "SharedResources" / "BaseThemes" / f"{TEMA}.json"
    tema.parent.mkdir(parents=True)
    shutil.copy(PASTA / "tema" / f"{TEMA}.json", tema)

    def escrever(caminho: Path, obj):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(json.dumps(obj, indent=2, ensure_ascii=False), "utf-8")

    escrever(RP / "definition.pbir", {"version": "4.0",
                                       "datasetReference": {"byPath": {"path": f"../{NOME}.SemanticModel"}}})
    escrever(d / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    escrever(d / "report.json", {
        "$schema": f"{SCHEMA}/report/1.2.0/schema.json",
        "themeCollection": {"baseTheme": {"name": TEMA, "reportVersionAtImport": "5.68",
                                          "type": "SharedResources"}},
        "layoutOptimization": "None",
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources",
                              "items": [{"name": TEMA, "path": f"BaseThemes/{TEMA}.json", "type": "BaseTheme"}]}],
    })
    paginas = {"visao_geral": ("Visão Geral", pagina_visao_geral()),
               "entregas": ("Entregas e Satisfação", pagina_entregas()),
               "clientes": ("Clientes e Frete", pagina_clientes())}
    escrever(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                                          "pageOrder": list(paginas), "activePageName": "visao_geral"})
    for pid, (nome, pagina) in paginas.items():
        escrever(d / "pages" / pid / "page.json", {
            "$schema": f"{SCHEMA}/page/2.0.0/schema.json", "name": pid, "displayName": nome,
            "displayOption": "FitToPage", "height": 720, "width": 1280})
        for vid, obj in pagina.visuais:
            escrever(d / "pages" / pid / "visuals" / vid / "visual.json", obj)


def main():
    gerar_modelo()
    gerar_relatorio()
    gerar_arquivo_dax()
    (PASTA / f"{NOME}.pbip").write_text(json.dumps({
        "version": "1.0", "artifacts": [{"report": {"path": f"{NOME}.Report"}}],
        "settings": {"enableAutoRecovery": True}}, indent=2), "utf-8")
    print(f"  Projeto Power BI: {(PASTA / f'{NOME}.pbip').relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
