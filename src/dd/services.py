"""Baixa camadas de serviços de mapa (WFS e ArcGIS REST) como GeoJSON, em páginas.

Serviço de mapa não tem arquivo fixo nem hash publicado: o que se baixa é um retrato da camada
no dia. A coleta confere que o número de feições bate com o que o serviço informa, quando ele
informa, e que nenhuma feição veio repetida entre páginas.

Três armadilhas destes serviços, achadas na E0:
- no WFS do ICMBio e do IBGE, o retângulo só funciona em SIRGAS 2000 (EPSG:4674), longitude
  primeiro, na versão 1.1.0;
- a FUNAI recusa a contagem (`resultType=hits`), mas entrega o GeoJSON na versão 1.0.0;
- o servidor da FUNAI não manda o certificado intermediário (ver `truststore` abaixo);
- o ArcGIS da ANM derruba a conexão com páginas de 1.000 polígonos; 100 funciona.
"""

import json
import time

import requests
import truststore

# O servidor da FUNAI não envia o certificado intermediário. O repositório de certificados do
# sistema completa a cadeia; o do Python, não. A verificação continua ligada.
truststore.inject_into_ssl()

HEADERS = {"User-Agent": "due-diligence-mineraria (projeto de portfolio)"}
PAGE = 1000


def _get(url: str, params: dict, tries: int = 6) -> dict:
    for attempt in range(tries):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=300)
            response.raise_for_status()
            if "json" not in response.headers.get("Content-Type", ""):
                # GeoServer devolve erro de parâmetro como XML com status 200.
                raise RuntimeError(f"{url}: resposta não é JSON: {response.text[:300]}")
            return response.json()
        except requests.ConnectionError, requests.Timeout:
            if attempt == tries - 1:
                raise
            time.sleep(10 * (attempt + 1))  # até 150 s no total: o IBGE derruba rajadas
    raise AssertionError("inalcançável")


def feature_key(feature: dict, key: str | None) -> str:
    """Identidade de uma feição: o id do GeoJSON, um campo, ou o conteúdo inteiro."""
    if key and key in feature.get("properties", {}):
        return str(feature["properties"][key])
    if key and key in feature:
        return str(feature[key])
    return feature.get("id") or json.dumps(feature, sort_keys=True)


def wfs_features(layer: dict, bbox: list[float] | None = None) -> list[dict]:
    version = layer.get("versao", "1.1.0")
    base = {
        "service": "WFS",
        "version": version,
        "request": "GetFeature",
        "typeName": layer["camada"],
        "outputFormat": "application/json",
    }
    box = bbox or layer.get("retangulo")
    if box:
        coords = ",".join(str(v) for v in box)
        base["bbox"] = coords if version == "1.0.0" else coords + ",EPSG:4674"
    if version != "1.0.0":
        base["srsName"] = "EPSG:4674"
    if version == "1.0.0":
        # O WFS 1.0.0 da FUNAI recusa startIndex: um pedido só, sem paginar.
        page = _get(layer["url"], base)
        _check(layer["arquivo"], page["features"], page.get("totalFeatures"))
        return page["features"]
    size = layer.get("pagina", PAGE)
    features: list[dict] = []
    total = None
    while True:
        page = _get(layer["url"], base | {"maxFeatures": size, "startIndex": len(features)})
        total = page.get("totalFeatures", page.get("numberMatched", total))
        features += page["features"]
        if len(page["features"]) < size:
            break
    _check(layer["arquivo"], features, total if isinstance(total, int) else None)
    return features


def arcgis_features(layer: dict, bbox: list[float] | None = None) -> list[dict]:
    url = layer["url"] + "/query"
    box = bbox or layer.get("retangulo")
    if box:
        return _arcgis_by_ids(layer, url, box)
    base = {"where": layer["filtro"], "f": "json"}
    total = _get(url, base | {"returnCountOnly": "true"})["count"]
    query = base | {"outFields": ",".join(layer["campos"]), "orderByFields": "OBJECTID"}
    query |= {"f": "geojson", "outSR": 4674, "resultRecordCount": layer.get("pagina", PAGE)}
    features: list[dict] = []
    while len(features) < total:
        page = _get(url, query | {"resultOffset": len(features)})
        if not page["features"]:
            break
        features += page["features"]
    _check(layer["arquivo"], features, total, "OBJECTID")
    return features


def _arcgis_by_ids(layer: dict, url: str, box: list[float]) -> list[dict]:
    """Consulta por retângulo em dois passos: os OBJECTID que tocam o retângulo, depois as
    feições por esses IDs, sem filtro espacial.

    Com filtro espacial, o ArcGIS da ANM conta e pagina errado: devolve a mesma feição duas
    vezes ou perde feições que a própria contagem incluía. A lista de IDs, sem repetição, é a
    referência, e o que volta tem de ser exatamente esse conjunto.
    """
    spatial = {
        "where": layer["filtro"],
        "geometry": ",".join(str(v) for v in box),
        "geometryType": "esriGeometryEnvelope",
        "inSR": 4674,
        "spatialRel": "esriSpatialRelIntersects",
        "returnIdsOnly": "true",
        "f": "json",
    }
    ids = sorted(set(_get(url, spatial).get("objectIds") or []))
    size = layer.get("pagina", PAGE)
    features: list[dict] = []
    for start in range(0, len(ids), size):
        chunk = ids[start : start + size]
        query = {
            "objectIds": ",".join(str(i) for i in chunk),
            "outFields": ",".join(layer["campos"]),
            "outSR": 4674,
            "f": "geojson",
        }
        features += _get(url, query)["features"]
    got = sorted(f["properties"]["OBJECTID"] for f in features)
    if got != ids:
        raise RuntimeError(f"{layer['arquivo']}: pedi {len(ids)} OBJECTID, vieram {len(got)}")
    return features


def _check(name: str, features: list[dict], total: int | None, key: str | None = None) -> None:
    unique = {feature_key(f, key) for f in features}
    if len(unique) != len(features):
        raise RuntimeError(f"{name}: {len(features)} feições, só {len(unique)} únicas")
    if total is not None and len(features) != total:
        raise RuntimeError(f"{name}: {len(features)} feições, o serviço diz {total}")


FETCHERS = {"wfs": wfs_features, "arcgis": arcgis_features}
