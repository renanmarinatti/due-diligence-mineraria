"""A due diligence de ponta a ponta: carrega as camadas, roda o núcleo e aplica as regras.

Serve à rodada do estado (E2) e ao relatório de um processo ou poligonal (E3).
"""

from dataclasses import dataclass

import geopandas as gpd
import pandas as pd

from dd import layers, rules
from dd.core import geodesic_area_ha, screen

LAYER_LABELS = {
    "direitos_minerarios": "Direito minerário",
    "ucs": "Unidade de conservação",
    "terras_indigenas": "Terra indígena",
    "cavernas": "Caverna",
    "rios": "Rio",
    "massas_dagua": "Massa d'água",
    "alvo": "Área do alvo",
}


def process_order(number: str) -> tuple[int, int] | None:
    """(ano, número) de um processo da ANM como "832879/2021"; None se não for um processo.
    O número é sequencial dentro do ano, então a tupla ordena os processos no tempo."""
    head, _, year = str(number).partition("/")
    if not (head.isdigit() and year.isdigit()):
        return None
    return int(year), int(head)


def mark_later(hits: pd.DataFrame, key: str) -> pd.DataFrame:
    """Marca `posterior` nos achados de direito minerário cujo processo é mais novo que o alvo.
    Alvo que não é processo (uma poligonal nova) é sempre o mais novo."""
    hits = hits.copy()
    hits["posterior"] = False
    rights = hits["camada"] == "direitos_minerarios"
    for i in hits.index[rights]:
        target, other = process_order(hits.at[i, key]), process_order(hits.at[i, "ref"])
        hits.at[i, "posterior"] = bool(target and other and other > target)
    return hits


@dataclass
class Layers:
    by_name: dict[str, gpd.GeoDataFrame]
    extra: pd.DataFrame


def load_layers() -> Layers:
    ucs = layers.cnuc()
    by_name = {
        "direitos_minerarios": layers.mining_rights(
            *sorted(layers.RAW.glob("sigmine_mg_vizinhos*.geojson"))
        ),
        "ucs": ucs,
        "terras_indigenas": layers.indigenous_lands(),
        "cavernas": layers.caves(),
        "rios": layers.rivers(),
        "massas_dagua": layers.water_bodies(),
    }
    extra = pd.DataFrame(
        {
            "camada": "ucs",
            "ref": ucs["ref"],
            "categoria": ucs["categoria"],
            "criacao": ucs["criacao"],
        }
    )
    return Layers(by_name, extra)


def analyze(
    targets: gpd.GeoDataFrame,
    loaded: Layers,
    config: dict,
    key: str = "PROCESSO",
    regime: str = "registro",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Achados classificados e veredito por alvo. `regime` (registro ou licenciamento) escolhe
    as regras que só valem para um deles; as regras da própria área só existem no registro."""
    targets = targets.copy()
    targets["area_ha"] = targets.geometry.map(geodesic_area_ha)
    search = config["busca_m"]
    hits = screen(targets, {name: (gdf, search[name]) for name, gdf in loaded.by_name.items()}, key)
    hits = mark_later(hits, key).assign(regime=regime)
    parts = [rules.classify(hits, config, loaded.extra)]
    if "alvo" in config and regime == "registro":
        parts.append(rules.target_findings(targets, config, key))
    findings = pd.concat(parts, ignore_index=True)
    keep = [c for c in [key, "FASE", "SUBS", "area_ha", "area_registrada_ha"] if c in targets]
    result = pd.DataFrame(targets[keep])
    result["veredito"] = rules.verdict(findings, result[key], key).to_numpy()
    return findings, result
