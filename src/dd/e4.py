"""E4: as regras territoriais em todos os processos de agregado de MG.

Registro de extração (548) e licenciamento (5.607 processos) contra as camadas que cobrem o
estado inteiro: unidades de conservação, terras indígenas e cavernas. Interferência com outros
processos e APP ficam de fora: os vizinhos e a drenagem só foram baixados em volta dos
registros de extração (E2), e o relatório da E4 diz isso.

Uso: uv run python -m dd.e4
"""

from pathlib import Path

import pandas as pd

from dd import layers, rules
from dd.analysis import Layers, analyze, load_layers

OUT = Path("data/interim")
TERRITORIAL = ["ucs", "terras_indigenas", "cavernas"]


def territorial_config(config: dict) -> dict:
    keep = {k: v for k, v in config.items() if k != "alvo"}
    keep["regras"] = [r for r in config["regras"] if r["camada"] in TERRITORIAL]
    keep["busca_m"] = {k: v for k, v in config["busca_m"].items() if k in TERRITORIAL}
    return keep


def main() -> None:
    full = load_layers()
    loaded = Layers({k: v for k, v in full.by_name.items() if k in TERRITORIAL}, full.extra)
    config = territorial_config(rules.load())
    frames, results = [], []
    for regime, name in [
        ("registro de extração", "sigmine_mg_registro_extracao.geojson"),
        ("licenciamento", "sigmine_mg_licenciamento.geojson"),
    ]:
        targets = layers.processes(layers.RAW / name)
        findings, result = analyze(targets, loaded, config)
        frames.append(findings.assign(regime=regime))
        results.append(result.assign(regime=regime))
    findings = pd.concat(frames, ignore_index=True)
    result = pd.concat(results, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    findings.to_csv(OUT / "e4_achados.csv", index=False)
    result.to_csv(OUT / "e4_veredito.csv", index=False)

    print(pd.crosstab(result["regime"], result["veredito"], margins=True).to_string())
    counted = findings[findings["classe"] != "borda"]
    per_process = counted.drop_duplicates(["regime", "regra", "PROCESSO"])
    print("processos por regra:")
    print(pd.crosstab(per_process["regra"], per_process["regime"]).to_string())
    print(
        "bordas:",
        findings[findings["classe"] == "borda"].groupby(["regime", "camada"]).size().to_dict(),
    )


if __name__ == "__main__":
    main()
