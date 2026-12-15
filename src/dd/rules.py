"""Aplica as regras de config/regras.yaml aos achados do núcleo.

Cada achado recebe a primeira regra que casar, na ordem do arquivo. Antes das regras, a
sobreposição mais fina que a incerteza da camada vira `borda`: aparece no relatório, mas não
conta como interferência. Achado que nenhuma regra pega vira `informacao`, sem norma.

O veredito de um alvo é a classe mais grave entre os achados dele:
impedimento > condicionante > indicacao > informacao > borda > livre.
"""

from pathlib import Path

import pandas as pd
import yaml

RULES = Path("config/regras.yaml")
SEVERITY = ["livre", "borda", "informacao", "indicacao", "condicionante", "impedimento"]


def load(path: Path = RULES) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def matches(rule: dict, hit: dict) -> bool:
    if rule["camada"] != hit["camada"]:
        return False
    if rule.get("sobrepoe") and hit["distancia_m"] > 0:
        return False
    if "distancia_max_m" in rule and hit["distancia_m"] > rule["distancia_max_m"]:
        return False
    if "tipo" in rule and hit["tipo"] not in rule["tipo"]:
        return False
    if "categoria" in rule and hit.get("categoria") not in rule["categoria"]:
        return False
    if "regime" in rule and hit.get("regime") not in rule["regime"]:
        return False
    if "posterior" in rule and bool(hit.get("posterior", False)) != rule["posterior"]:
        return False
    return True


def classify_hit(hit: dict, config: dict) -> dict:
    tolerance = config.get("tolerancia_m", {}).get(hit["camada"])
    overlaps = hit["distancia_m"] == 0 and hit["area_sobreposta_m2"] > 0
    if (
        tolerance is not None
        and hit["distancia_m"] == 0
        and not (overlaps and hit["largura_media_m"] >= tolerance)
    ):
        return {
            "regra": "borda",
            "classe": "borda",
            "motivo": f"Sobreposição mais fina que a incerteza da camada ({tolerance} m)",
            "norma": "",
            "conferir": False,
        }
    for rule in config["regras"]:
        if matches(rule, hit):
            return {
                "regra": rule["id"],
                "classe": rule["classe"],
                "motivo": rule["motivo"],
                "norma": rule["norma"],
                "conferir": bool(rule.get("conferir", False)),
            }
    return {"regra": "", "classe": "informacao", "motivo": "", "norma": "", "conferir": False}


def classify(hits: pd.DataFrame, config: dict, extra: pd.DataFrame | None = None) -> pd.DataFrame:
    """Classifica cada achado. `extra` traz colunas a mais por (camada, ref), como a categoria
    da UC, que as regras podem usar."""
    table = hits.copy()
    if extra is not None and not table.empty:
        table = table.merge(extra, on=["camada", "ref"], how="left")
    rows = [classify_hit(hit, config) for hit in table.to_dict("records")]
    return pd.concat([table.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def target_findings(targets: pd.DataFrame, config: dict, key: str = "PROCESSO") -> pd.DataFrame:
    """Regras sobre a própria área-alvo: área acima do máximo do regime e, quando há área
    registrada, desenho que não bate com o registro. `area_ha` é a área geodésica."""
    spec = config["alvo"]
    rules_by_id = {rule["id"]: rule for rule in spec["regras"]}
    shown = targets["area_ha"].round(2)
    selected = [("alvo-area", shown > spec["area_max_ha"])]
    if "area_registrada_ha" in targets:
        gap = (shown - targets["area_registrada_ha"]).abs()
        selected.append(("alvo-area-divergente", gap > spec["area_divergencia_ha"]))
    frames = []
    for rule_id, mask in selected:
        rule, hit = rules_by_id[rule_id], targets[mask]
        frames.append(
            pd.DataFrame(
                {
                    key: hit[key],
                    "camada": "alvo",
                    "ref": hit[key],
                    "nome": [f"{a:.2f} ha" for a in hit["area_ha"]],
                    "regra": rule_id,
                    "classe": rule["classe"],
                    "motivo": rule["motivo"],
                    "norma": rule["norma"],
                    "conferir": bool(rule.get("conferir", False)),
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def verdict(findings: pd.DataFrame, targets: pd.Series, key: str = "PROCESSO") -> pd.Series:
    """Classe mais grave de cada alvo; `livre` para quem não tem achado nenhum."""
    rank = findings["classe"].map(SEVERITY.index)
    worst = rank.groupby(findings[key]).max().map(lambda i: SEVERITY[i])
    return worst.reindex(targets).fillna("livre")
