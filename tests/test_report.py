import json
import shutil

import geopandas as gpd
import matplotlib
import pandas as pd
import typst
from shapely.geometry import box

from dd import report

matplotlib.use("Agg")


def _findings():
    common = {"PROCESSO": "1/2026", "distancia_m": 0.0, "fracao_do_alvo": 1.0}
    return pd.DataFrame(
        [
            common
            | {
                "camada": "direitos_minerarios",
                "ref": "830746/1980",
                "nome": "BAUXITA",
                "tipo": "REQUERIMENTO DE LAVRA",
                "classe": "condicionante",
                "motivo": "Área onerada",
                "norma": "Decreto 9.406/2018, art. 8º",
                "conferir": False,
            },
            common
            | {
                "camada": "rios",
                "ref": "x",
                "nome": "",
                "tipo": "Permanente",
                "distancia_m": 45.0,
                "classe": "indicacao",
                "motivo": "Possível APP",
                "norma": "Lei 12.651/2012",
                "conferir": False,
            },
            common
            | {
                "camada": "direitos_minerarios",
                "ref": "2",
                "nome": "",
                "tipo": "",
                "classe": "borda",
                "motivo": "",
                "norma": "",
                "conferir": False,
            },
        ]
    )


def test_report_data_orders_by_severity_and_counts_edges():
    target = gpd.GeoDataFrame({"PROCESSO": ["1/2026"]}, geometry=[box(-44, -20, -43.99, -19.99)])
    result = pd.DataFrame(
        [
            {
                "PROCESSO": "1/2026",
                "FASE": "F",
                "SUBS": "CASCALHO",
                "area_ha": 2.74,
                "veredito": "condicionante",
            }
        ]
    )
    data = report.report_data(target, _findings(), result)
    assert [a["classe"] for a in data["achados"]] == ["Condicionante", "Indicação"]
    assert data["bordas"] == 1
    assert data["area_ha"] == "2,74"
    assert data["achados"][1]["achado"].startswith("sem nome na base")
    assert data["achados"][1]["onde"] == "a 45 m"


def test_template_compiles_with_synthetic_data(tmp_path):
    target = gpd.GeoDataFrame({"PROCESSO": ["1/2026"]}, geometry=[box(-44, -20, -43.99, -19.99)])
    result = pd.DataFrame(
        [
            {
                "PROCESSO": "1/2026",
                "FASE": "F",
                "SUBS": "C",
                "area_ha": 1.0,
                "veredito": "condicionante",
            }
        ]
    )
    data = report.report_data(target, _findings(), result)
    (tmp_path / "dados.json").write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    fig = matplotlib.pyplot.figure(figsize=(1, 1))
    fig.savefig(tmp_path / "mapa.png")
    shutil.copy(report.TEMPLATE, tmp_path / "relatorio.typ")
    pdf = tmp_path / "r.pdf"
    typst.compile(str(tmp_path / "relatorio.typ"), output=str(pdf))
    assert pdf.read_bytes()[:4] == b"%PDF"
