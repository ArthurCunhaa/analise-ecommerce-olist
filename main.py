"""Roda o pipeline completo: download -> limpeza/SQL -> análise -> Power BI."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import etapa1_baixar_dados
import etapa2_limpar_e_carregar
import etapa3_analise
import etapa4_exportar_powerbi
import etapa5_gerar_pbip

ETAPAS = [
    ("1/5 Baixando os dados da Olist (Kaggle)", etapa1_baixar_dados.main),
    ("2/5 Limpando e carregando no SQLite", etapa2_limpar_e_carregar.main),
    ("3/5 Analisando com SQL + Python", etapa3_analise.main),
    ("4/5 Exportando dados para o Power BI", etapa4_exportar_powerbi.main),
    ("5/5 Gerando o projeto do dashboard (PBIP)", etapa5_gerar_pbip.main),
]

if __name__ == "__main__":
    for titulo, func in ETAPAS:
        print(f"\n=== {titulo} ===")
        func()
    print("\nPronto! Relatório em reports/relatorio.md.")
    print("Dashboard: abra powerbi/dashboard_olist.pbix (ou o .pbip) e clique em Atualizar.")
