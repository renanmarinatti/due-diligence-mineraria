"""E2: as regras nos 548 processos de registro de extração de MG.

Uso: uv run python -m dd.e2
"""

from pathlib import Path

from dd import layers, rules
from dd.analysis import analyze, load_layers

OUT = Path("data/interim")


def main() -> None:
    targets = layers.processes(layers.RAW / "sigmine_mg_registro_extracao.geojson")
    findings, result = analyze(targets, load_layers(), rules.load())
    OUT.mkdir(parents=True, exist_ok=True)
    findings.to_csv(OUT / "e2_achados.csv", index=False)
    result.to_csv(OUT / "e2_veredito.csv", index=False)

    print(f"{len(targets)} processos, {len(findings)} achados")
    print("veredito:", result["veredito"].value_counts().to_dict())
    counted = findings[findings["classe"] != "borda"]
    print("regras:", counted.groupby("regra")["PROCESSO"].nunique().to_dict())
    print("bordas:", findings[findings["classe"] == "borda"].groupby("camada").size().to_dict())


if __name__ == "__main__":
    main()
