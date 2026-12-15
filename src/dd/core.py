"""O núcleo da due diligence: o que de cada camada está sobre a área ou perto dela.

Para cada área-alvo e cada camada, devolve as feições a até `within_m` metros, com a área
sobreposta, a fração da área-alvo que ela cobre e a distância mínima. Não decide nada: dizer o
que é impedimento, condicionante ou ruído de borda é papel das regras (E2).

Medida em graus não tem sentido (um grau de longitude encolhe com a latitude), então toda
conta é feita no UTM da zona do alvo, em SIRGAS 2000. Os candidatos saem do índice espacial
da camada, em graus e com folga, e só eles são reprojetados.
"""

import math
from dataclasses import asdict, dataclass

import geopandas as gpd
import pandas as pd
from pyproj import Geod
from shapely.geometry.base import BaseGeometry

CRS = "EPSG:4674"
METERS_PER_DEGREE = 111_320
GEOD = Geod(ellps="GRS80")  # o elipsoide do SIRGAS 2000


@dataclass(frozen=True)
class Hit:
    camada: str
    ref: str
    nome: str
    tipo: str
    distancia_m: float
    area_sobreposta_m2: float
    fracao_do_alvo: float
    largura_media_m: float


def utm_crs(geom: BaseGeometry) -> str:
    """SIRGAS 2000 UTM da zona do centro da geometria, hemisfério sul (EPSG 31978 a 31985)."""
    point = geom.representative_point()
    zone = int((point.x + 180) // 6) + 1
    if point.y >= 0 or not 18 <= zone <= 25:
        raise ValueError(f"fora do Brasil ao sul do equador: zona {zone}, latitude {point.y}")
    return f"EPSG:{31960 + zone}"


def geodesic_area_ha(geom: BaseGeometry) -> float:
    """Área no elipsoide, em hectares, como a ANM registra.

    Para área, nenhuma projeção serve sem erro: no UTM, a escala varia de -0,04% no meridiano
    central a mais de +0,1% na borda da zona, o bastante para pôr um processo de 5,00 ha acima
    do limite de 5 ha. A área geodésica reproduz o campo AREA_HA do SIGMINE.
    """
    return abs(GEOD.geometry_area_perimeter(geom)[0]) / 1e4


def mean_width(piece: BaseGeometry) -> float:
    """Largura média de uma faixa: 2 x área / perímetro.

    Para uma faixa longa e fina, é a largura dela; para um quadrado de lado L, dá L/2. Mede se
    uma sobreposição é um fio ao longo da divisa (arredondamento de coordenada, erro de
    digitalização) ou um pedaço de verdade, sem depender do tamanho da área-alvo.
    """
    return 2 * piece.area / piece.length if piece.length else 0.0


def search_margin(geom: BaseGeometry, within_m: float) -> float:
    """Folga em graus que cobre `within_m` metros em qualquer direção, com sobra."""
    lat = abs(geom.representative_point().y)
    return within_m / (METERS_PER_DEGREE * math.cos(math.radians(lat))) * 1.5 + 1e-6


def find(
    target: BaseGeometry,
    layer: gpd.GeoDataFrame,
    name: str,
    within_m: float = 0.0,
    exclude: str | None = None,
) -> list[Hit]:
    """Feições de `layer` a até `within_m` metros de `target` (ambos em EPSG:4674)."""
    window = target.buffer(search_margin(target, within_m))
    candidates = layer.iloc[layer.sindex.query(window, predicate="intersects")]
    if exclude is not None:
        candidates = candidates[candidates["ref"] != exclude]
    if candidates.empty:
        return []
    crs = utm_crs(target)
    local = gpd.GeoSeries([target], crs=CRS).to_crs(crs).iloc[0]
    projected = candidates.to_crs(crs)
    hits = []
    for row in projected.itertuples():
        distance = local.distance(row.geometry)
        if distance > within_m:
            continue
        piece = local.intersection(row.geometry) if distance == 0 else None
        overlap = piece.area if piece is not None else 0.0
        hits.append(
            Hit(
                camada=name,
                ref=str(row.ref),
                nome=str(row.nome or ""),
                tipo=str(row.tipo or ""),
                distancia_m=round(distance, 2),
                area_sobreposta_m2=round(overlap, 2),
                fracao_do_alvo=round(overlap / local.area, 6) if local.area else 0.0,
                largura_media_m=round(mean_width(piece), 3) if overlap else 0.0,
            )
        )
    return hits


def screen(
    targets: gpd.GeoDataFrame,
    layers: dict[str, tuple[gpd.GeoDataFrame, float]],
    key: str = "PROCESSO",
) -> pd.DataFrame:
    """Roda `find` para cada alvo e cada camada; uma linha por achado.

    `layers` mapeia o nome da camada para (camada, distância de busca em metros). A camada
    de direitos minerários exclui o próprio processo do alvo.
    """
    rows = []
    for target in targets.itertuples():
        for name, (layer, within_m) in layers.items():
            own = getattr(target, key) if name == "direitos_minerarios" else None
            for hit in find(target.geometry, layer, name, within_m, exclude=own):
                rows.append({key: getattr(target, key)} | asdict(hit))
    columns = [key, *Hit.__dataclass_fields__]
    return pd.DataFrame(rows, columns=columns)
