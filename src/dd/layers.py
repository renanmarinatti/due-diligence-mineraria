"""Lê as fontes baixadas e devolve cada camada num formato comum.

Toda camada sai como GeoDataFrame em SIRGAS 2000 (EPSG:4674) com três colunas além da
geometria: `ref` (identificador na fonte), `nome` e `tipo` (a classe que as regras da E2 vão
usar: grupo da UC, fase da terra indígena, regime do rio). O GeoJSON declara EPSG:4326 por
norma, mas as coordenadas pedidas aos serviços são SIRGAS 2000; a diferença entre os dois é
menor que um metro, e a camada é marcada como 4674 sem reprojetar.

Os processos do SIGMINE saem um por processo: um processo pode ter mais de um polígono (no
licenciamento de MG, 5.772 polígonos para 5.607 processos), e a análise é do processo.
"""

from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import make_valid

RAW = Path("data/raw")
INTERIM = Path("data/interim")
CRS = "EPSG:4674"
COLUMNS = ["ref", "nome", "tipo", "geometry"]


def _read(path: Path, **kwargs) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(path, **kwargs)
    return gdf.set_crs(CRS, allow_override=True)


def repair(gdf: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, int]:
    """Conserta geometrias inválidas e diz quantas precisaram de conserto."""
    invalid = ~gdf.is_valid
    if invalid.any():
        gdf = gdf.copy()
        gdf.loc[invalid, "geometry"] = gdf.loc[invalid, "geometry"].map(make_valid)
    return gdf, int(invalid.sum())


def processes(source: Path | gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Um registro por processo, com a união dos polígonos e os atributos do primeiro."""
    gdf, _ = repair(source if isinstance(source, gpd.GeoDataFrame) else _read(source))
    keep = ["PROCESSO", "FASE", "SUBS", "USO", "ULT_EVENTO"]
    attrs = gdf.groupby("PROCESSO", sort=True)[keep[1:]].first()
    shapes = gdf.dissolve(by="PROCESSO")[["geometry"]]
    out = shapes.join(attrs).reset_index()
    grouped = gdf.groupby("PROCESSO")
    out["poligonos"] = grouped.size().reindex(out["PROCESSO"]).to_numpy()
    if "AREA_HA" in gdf:
        out["area_registrada_ha"] = grouped["AREA_HA"].sum().reindex(out["PROCESSO"]).to_numpy()
    return gpd.GeoDataFrame(out, geometry="geometry", crs=CRS)


def _fix_text(value):
    # O shapefile do CNUC é UTF-8, mas um campo foi cortado no meio de um caractere
    # acentuado. Lido como latin1 (que aceita qualquer byte), cada campo volta a UTF-8 e só o
    # caractere quebrado é trocado.
    if isinstance(value, str):
        return value.encode("latin1").decode("utf-8", errors="replace")
    return value


def cnuc(uf: str = "MINAS GERAIS") -> gpd.GeoDataFrame:
    gdf = gpd.read_file(INTERIM / "shp_cnuc_2025_08" / "cnuc_2025_08.shp", encoding="latin1")
    for column in gdf.columns.drop("geometry"):
        gdf[column] = gdf[column].map(_fix_text)
    gdf = gdf[gdf["uf"].str.contains(uf, na=False)]
    gdf, _ = repair(gdf.to_crs(CRS))
    out = pd.DataFrame(
        {
            "ref": gdf["cd_cnuc"],
            "nome": gdf["nome_uc"],
            "tipo": gdf["grupo"],
            "categoria": gdf["categoria"],
            "esfera": gdf["esfera"],
            "criacao": gdf["cria_ano"],
        }
    )
    return gpd.GeoDataFrame(out, geometry=gdf.geometry.values, crs=CRS)


def indigenous_lands() -> gpd.GeoDataFrame:
    gdf, _ = repair(_read(RAW / "funai_terras_indigenas_mg.geojson"))
    out = pd.DataFrame(
        {
            "ref": gdf["terrai_codigo"].astype(str),
            "nome": gdf["terrai_nome"],
            "tipo": gdf["fase_ti"],
        }
    )
    return gpd.GeoDataFrame(out, geometry=gdf.geometry.values, crs=CRS)


def caves() -> gpd.GeoDataFrame:
    gdf = _read(RAW / "canie_cavernas_mg.geojson")
    out = pd.DataFrame(
        {"ref": gdf["num_canie"].astype(str), "nome": gdf["nome"], "tipo": gdf["nvl_valida"]}
    )
    return gpd.GeoDataFrame(out, geometry=gdf.geometry.values, crs=CRS)


def _read_clips(stem: str) -> gpd.GeoDataFrame:
    """Junta os recortes de uma camada (em volta do registro e do licenciamento), sem repetir
    feição: os retângulos dos dois grupos se sobrepõem."""
    parts = [_read(p) for p in sorted(RAW.glob(f"{stem}*.geojson"))]
    gdf = pd.concat(parts, ignore_index=True).drop_duplicates("id", ignore_index=True)
    return gpd.GeoDataFrame(gdf, geometry="geometry", crs=CRS)


def rivers() -> gpd.GeoDataFrame:
    gdf = _read_clips("ibge_bc250_drenagem")
    out = pd.DataFrame({"ref": gdf["id"], "nome": gdf["nome"], "tipo": gdf["regime"]})
    return gpd.GeoDataFrame(out, geometry=gdf.geometry.values, crs=CRS)


def water_bodies() -> gpd.GeoDataFrame:
    gdf, _ = repair(_read_clips("ibge_bc250_massa_dagua"))
    out = pd.DataFrame({"ref": gdf["id"], "nome": gdf["nome"], "tipo": gdf["tipomassadagua"]})
    return gpd.GeoDataFrame(out, geometry=gdf.geometry.values, crs=CRS)


def mining_rights(*paths: Path) -> gpd.GeoDataFrame:
    """Processos da ANM como camada: o direito minerário que já está em cima da área.

    Vários recortes entram juntos; um polígono que aparece em dois (mesmo OBJECTID) conta uma
    vez, antes de juntar os polígonos de cada processo."""
    frames = [_read(p) for p in paths]
    merged = pd.concat(frames, ignore_index=True).drop_duplicates("OBJECTID", ignore_index=True)
    gdf = processes(gpd.GeoDataFrame(merged, geometry="geometry", crs=CRS))
    out = pd.DataFrame({"ref": gdf["PROCESSO"], "nome": gdf["SUBS"], "tipo": gdf["FASE"]})
    return gpd.GeoDataFrame(out, geometry=gdf.geometry.values, crs=CRS)
