import zipfile

import pytest

from dd import collect
from dd.collect import merged_boxes, read_manifest, safe_extract, write_manifest
from dd.services import feature_key


def _square(x, y, side=0.001):
    ring = [[x, y], [x + side, y], [x + side, y + side], [x, y + side], [x, y]]
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]}}


def test_safe_extract_refuses_path_outside_target(tmp_path):
    archive = tmp_path / "ruim.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("../fora.txt", "x")
    with pytest.raises(RuntimeError, match="fora do destino"):
        safe_extract(archive, tmp_path / "destino")


def test_manifest_round_trip(tmp_path):
    path = tmp_path / "manifesto.csv"
    row = {"arquivo": "a.zip", "fonte": "u", "coletado_em": "2026-12-15", "bytes": "3"}
    row |= {"sha256": "s"}
    write_manifest({"a.zip": row}, path)
    assert read_manifest(path) == {"a.zip": row}


def test_merged_boxes_fuses_neighbours_and_keeps_far_ones_apart():
    near = [_square(-45.0, -20.0), _square(-45.005, -20.0)]
    far = [_square(-43.0, -18.0)]
    boxes = merged_boxes(near + far, margin=0.01)
    assert len(boxes) == 2
    west = min(boxes)
    assert west[0] == pytest.approx(-45.015) and west[2] == pytest.approx(-44.989)


def test_feature_key_prefers_field_then_id():
    f = {"id": "camada.7", "properties": {"OBJECTID": 42}}
    assert feature_key(f, "OBJECTID") == "42"
    assert feature_key(f, "id") == "camada.7"
    assert feature_key(f, None) == "camada.7"


def _fake_service(monkeypatch, ids, returned):
    from dd import services

    def fake_get(url, params, tries=4):
        if params.get("returnIdsOnly"):
            return {"objectIds": ids}
        asked = {int(i) for i in params["objectIds"].split(",")}
        return {"features": [{"properties": {"OBJECTID": i}} for i in returned if i in asked]}

    monkeypatch.setattr(services, "_get", fake_get)
    layer = {"arquivo": "t", "url": "u", "filtro": "1 = 1", "campos": ["OBJECTID"], "pagina": 2}
    return services.arcgis_features(layer, [0, 0, 1, 1])


def test_arcgis_box_query_dedupes_ids_and_pages(monkeypatch):
    got = _fake_service(monkeypatch, [3, 1, 3, 2], [1, 2, 3])
    assert [f["properties"]["OBJECTID"] for f in got] == [1, 2, 3]


def test_arcgis_box_query_refuses_missing_features(monkeypatch):
    with pytest.raises(RuntimeError, match="pedi 3"):
        _fake_service(monkeypatch, [1, 2, 3], [1, 3])


def test_fetch_clip_resumes_from_saved_batches(tmp_path, monkeypatch):
    calls = []

    def fake(layer, bbox):
        calls.append(bbox[0])
        # o retângulo 1 e o 2 devolvem a mesma feição "b": entra uma vez só
        ids = {0: ["a"], 1: ["b"], 2: ["b", "c"], 3: ["d"], 4: ["e"]}[bbox[0]]
        return [{"type": "Feature", "id": i, "properties": {}, "geometry": None} for i in ids]

    monkeypatch.setitem(collect.FETCHERS, "falso", fake)
    layer = {"tipo": "falso", "lote": 2}
    boxes = [[i, 0, i + 1, 1] for i in range(5)]
    batches = tmp_path / "lotes"
    # primeira coleta "cai" depois do primeiro lote: só ele fica gravado
    collect.save(
        [{"type": "Feature", "id": "a", "properties": {}, "geometry": None}],
        batches / "00000.geojson",
    )
    found = collect.fetch_clip(layer, boxes, batches)
    assert sorted(calls) == [2, 3, 4]
    assert sorted(found) == ["a", "b", "c", "d", "e"]
