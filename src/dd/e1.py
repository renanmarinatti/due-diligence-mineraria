"""E1: o núcleo nos 548 processos de registro de extração de MG, sem regras ainda.

Distâncias de busca: sobreposição (0 m) para direito minerário, UC e terra indígena; 250 m para
caverna (a área de influência provisória da Resolução CONAMA 347/2004); 100 m para rio e massa
d'água, porque a drenagem de 1:250.000 tem incerteza de posição dessa ordem. Os limiares de
verdade são da E2.

Uso: uv run python -m dd.e1
"""

import time
from pathlib import Path

from dd import layers
from dd.core import screen

RAW = layers.RAW
OUT = Path("data/interim")


def main() -> None:
    start = time.perf_counter()
    targets = layers.processes(RAW / "sigmine_mg_registro_extracao.geojson")
    loaded = {
        "direitos_minerarios": (layers.mining_rights(RAW / "sigmine_mg_vizinhos.geojson"), 0),
        "ucs": (layers.cnuc(), 0),
        "terras_indigenas": (layers.indigenous_lands(), 0),
        "cavernas": (layers.caves(), 250),
        "rios": (layers.rivers(), 100),
        "massas_dagua": (layers.water_bodies(), 100),
    }
    table = screen(targets, loaded)
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "e1_achados.csv", index=False)
    print(f"{len(targets)} processos, {len(table)} achados, {time.perf_counter() - start:.0f} s")
    by_layer = table.groupby("camada")["PROCESSO"].nunique()
    print("processos com achado, por camada:", by_layer.to_dict())
    print("processos sem achado nenhum:", len(targets) - table["PROCESSO"].nunique())


if __name__ == "__main__":
    main()
