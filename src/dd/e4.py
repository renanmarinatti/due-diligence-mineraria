"""E4: as regras completas em todos os processos de agregado de MG.

Registro de extração (548) e licenciamento (5.607 processos) contra todas as camadas: outros
direitos minerários, unidades de conservação, terras indígenas, cavernas e água. Os vizinhos e
a drenagem foram baixados em volta dos dois grupos de processos (config/fontes.yaml,
`recortes`). As regras da própria área (5 ha) só valem para o registro de extração.

Imprime também o veredito só com as camadas territoriais, o recorte da primeira versão da E4.

Uso: uv run python -m dd.e4
"""

from pathlib import Path

import pandas as pd

from dd import layers, rules
from dd.analysis import analyze, load_layers

OUT = Path("data/interim")
TERRITORIAL = ["ucs", "terras_indigenas", "cavernas"]
REGIMES = [
    ("registro", "sigmine_mg_registro_extracao.geojson"),
    ("licenciamento", "sigmine_mg_licenciamento.geojson"),
]


def main() -> None:
    loaded = load_layers()
    config = rules.load()
    frames, results = [], []
    for regime, name in REGIMES:
        targets = layers.processes(layers.RAW / name)
        findings, result = analyze(targets, loaded, config, regime=regime)
        frames.append(findings.assign(regime=regime))
        results.append(result.assign(regime=regime))
    findings = pd.concat(frames, ignore_index=True)
    result = pd.concat(results, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    findings.to_csv(OUT / "e4_achados.csv", index=False)
    result.to_csv(OUT / "e4_veredito.csv", index=False)

    print("veredito com todas as camadas:")
    print(pd.crosstab(result["regime"], result["veredito"], margins=True).to_string())
    territorial = []
    for regime, part in result.groupby("regime"):
        own = findings[(findings["regime"] == regime) & findings["camada"].isin(TERRITORIAL)]
        territorial.append(rules.verdict(own, part["PROCESSO"]).rename(regime))
    print("veredito só com as camadas territoriais:")
    print(pd.concat(territorial, axis=1).apply(pd.Series.value_counts).fillna(0).astype(int))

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
