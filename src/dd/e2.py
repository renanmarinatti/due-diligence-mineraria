"""E2: as regras nos 548 processos de registro de extração de MG.

Uso: uv run python -m dd.e2
"""

from pathlib import Path

import pandas as pd

from dd import layers, rules
from dd.core import geodesic_area_ha, screen

OUT = Path("data/interim")


def main() -> None:
    config = rules.load()
    search = config["busca_m"]
    targets = layers.processes(layers.RAW / "sigmine_mg_registro_extracao.geojson")
    targets["area_ha"] = targets.geometry.map(geodesic_area_ha)
    ucs = layers.cnuc()
    loaded = {
        "direitos_minerarios": layers.mining_rights(layers.RAW / "sigmine_mg_vizinhos.geojson"),
        "ucs": ucs,
        "terras_indigenas": layers.indigenous_lands(),
        "cavernas": layers.caves(),
        "rios": layers.rivers(),
        "massas_dagua": layers.water_bodies(),
    }
    hits = screen(targets, {name: (gdf, search[name]) for name, gdf in loaded.items()})
    extra = pd.DataFrame({"camada": "ucs", "ref": ucs["ref"], "categoria": ucs["categoria"]})
    findings = pd.concat(
        [rules.classify(hits, config, extra), rules.target_findings(targets, config)],
        ignore_index=True,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    findings.to_csv(OUT / "e2_achados.csv", index=False)
    result = targets[["PROCESSO", "FASE", "SUBS", "area_ha"]].copy()
    result["veredito"] = rules.verdict(findings, result["PROCESSO"]).to_numpy()
    result.to_csv(OUT / "e2_veredito.csv", index=False)

    print(f"{len(targets)} processos, {len(findings)} achados")
    print("veredito:", result["veredito"].value_counts().to_dict())
    counted = findings[findings["classe"] != "borda"]
    print("regras:", counted.groupby("regra")["PROCESSO"].nunique().to_dict())
    print("bordas:", findings[findings["classe"] == "borda"].groupby("camada").size().to_dict())


if __name__ == "__main__":
    main()
