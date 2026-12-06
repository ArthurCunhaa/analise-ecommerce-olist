"""
Etapa 1 - Baixar os dados brutos.

Fonte: "Brazilian E-Commerce Public Dataset by Olist" (Kaggle)
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
Licença: CC BY-NC-SA 4.0. Dados reais e anonimizados de cerca de 100 mil
pedidos feitos entre 2016 e 2018 em marketplaces brasileiros.

O download usa a biblioteca oficial `kagglehub`. Para datasets públicos
não é preciso login. Os CSVs são copiados para data/raw/.
"""
import shutil
from pathlib import Path

import kagglehub

RAIZ = Path(__file__).resolve().parents[1]
PASTA_RAW = RAIZ / "data" / "raw"
DATASET = "olistbr/brazilian-ecommerce"

# tabelas não usadas nesta análise (geolocalização tem 1 milhão de linhas)
IGNORAR = {"olist_geolocation_dataset.csv", "product_category_name_translation.csv"}


def main():
    PASTA_RAW.mkdir(parents=True, exist_ok=True)
    origem = Path(kagglehub.dataset_download(DATASET))
    for csv in sorted(origem.glob("*.csv")):
        if csv.name in IGNORAR:
            continue
        shutil.copy(csv, PASTA_RAW / csv.name)
        print(f"  {csv.name:<42} {csv.stat().st_size / 1e6:6.1f} MB")
    print(f"  Dados brutos em {PASTA_RAW.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
