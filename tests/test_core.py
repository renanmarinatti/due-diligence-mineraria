"""O núcleo contra geometrias sintéticas de resposta conhecida.

As geometrias são desenhadas em metros (SIRGAS 2000 UTM 23S, perto de -44°, -20°) e passadas
para graus, como as camadas reais chegam. O teste confere que o núcleo devolve, em metros, o
que foi desenhado.
"""

import json

import geopandas as gpd
import pytest
from shapely.geometry import Point, box

from dd.core import find, mean_width, screen, search_margin, utm_crs
from dd.layers import processes

E0, N0 = 600_000, 7_790_000  # perto de -44°, -20°


def to_degrees(*geoms, crs="EPSG:31983"):
    return list(gpd.GeoSeries(list(geoms), crs=crs).to_crs("EPSG:4674"))


def layer(*geoms, crs="EPSG:31983", tipo="x"):
    refs = [str(i) for i in range(len(geoms))]
    return gpd.GeoDataFrame(
        {"ref": refs, "nome": refs, "tipo": [tipo] * len(geoms)},
        geometry=to_degrees(*geoms, crs=crs),
        crs="EPSG:4674",
    )


TARGET = to_degrees(box(E0, N0, E0 + 100, N0 + 100))[0]  # 1 ha


def test_target_inside_a_big_area_is_fully_covered():
    (hit,) = find(TARGET, layer(box(E0 - 500, N0 - 500, E0 + 500, N0 + 500)), "uc")
    assert hit.distancia_m == 0
    assert hit.fracao_do_alvo == pytest.approx(1, abs=1e-4)


def test_partial_overlap_is_measured_in_square_meters():
    (hit,) = find(TARGET, layer(box(E0 + 90, N0 + 50, E0 + 200, N0 + 70)), "uc")
    assert hit.area_sobreposta_m2 == pytest.approx(200, abs=0.5)
    assert hit.fracao_do_alvo == pytest.approx(0.02, abs=1e-4)


def test_one_meter_away_is_not_an_overlap_but_is_near():
    far = layer(box(E0 + 101, N0, E0 + 200, N0 + 100))
    assert find(TARGET, far, "uc") == []
    (hit,) = find(TARGET, far, "uc", within_m=5)
    assert hit.distancia_m == pytest.approx(1, abs=0.05)
    assert hit.area_sobreposta_m2 == 0


def test_shared_edge_touches_with_no_area():
    (hit,) = find(TARGET, layer(box(E0 + 100, N0, E0 + 200, N0 + 100)), "uc", within_m=0.01)
    assert hit.distancia_m < 0.01
    assert hit.area_sobreposta_m2 < 0.01


def test_point_layer_by_distance():
    caves = layer(Point(E0 + 300, N0 + 50), Point(E0 + 50, N0 + 50))
    hits = find(TARGET, caves, "cavernas", within_m=250)
    assert sorted(h.distancia_m for h in hits) == pytest.approx([0, 200], abs=0.05)


@pytest.mark.parametrize("crs", ["EPSG:31983", "EPSG:31982"])
def test_search_margin_reaches_east_west_at_any_latitude(crs):
    # Em graus, 900 m a leste é uma distância diferente em cada latitude; a busca não pode
    # perder o vizinho por isso. EPSG:31982 aqui fica perto de -33°, no RS.
    e, n = (E0, N0) if crs == "EPSG:31983" else (E0, 6_350_000)
    target = to_degrees(box(e, n, e + 10, n + 10), crs=crs)[0]
    (hit,) = find(target, layer(Point(e + 910, n + 5), crs=crs), "x", within_m=1000)
    assert hit.distancia_m == pytest.approx(900, abs=0.5)
    assert search_margin(target, 1000) > 1000 / 111_320


def test_utm_zone_from_longitude():
    assert utm_crs(Point(-44.5, -20)) == "EPSG:31983"
    assert utm_crs(Point(-41.0, -18)) == "EPSG:31984"
    assert utm_crs(Point(-50.0, -19)) == "EPSG:31982"
    with pytest.raises(ValueError):
        utm_crs(Point(-44.5, 2))


def test_screen_excludes_the_target_own_process():
    targets = gpd.GeoDataFrame({"PROCESSO": ["0"]}, geometry=[TARGET], crs="EPSG:4674")
    rights = layer(box(E0, N0, E0 + 100, N0 + 100), box(E0 + 50, N0, E0 + 150, N0 + 100))
    table = screen(targets, {"direitos_minerarios": (rights, 0)})
    assert list(table["ref"]) == ["1"]
    assert table["area_sobreposta_m2"].iloc[0] == pytest.approx(5000, abs=1)


def test_processes_merges_polygons_of_one_process(tmp_path):
    squares = to_degrees(box(E0, N0, E0 + 10, N0 + 10), box(E0 + 20, N0, E0 + 30, N0 + 10))
    feature = lambda g, p: {  # noqa: E731
        "type": "Feature",
        "geometry": g.__geo_interface__,
        "properties": {"PROCESSO": p, "FASE": "F", "SUBS": "CASCALHO", "USO": "", "ULT_EVENTO": ""},
    }
    path = tmp_path / "p.geojson"
    features = [feature(squares[0], "1/2020"), feature(squares[1], "1/2020")]
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    out = processes(path)
    assert len(out) == 1
    assert out["poligonos"].iloc[0] == 2


def test_mean_width_tells_a_sliver_from_a_real_overlap():
    sliver = box(0, 0, 500, 0.05)  # 25 m² ao longo de 500 m: 5 cm de largura
    assert mean_width(sliver) == pytest.approx(0.05, rel=1e-3)
    assert mean_width(box(0, 0, 100, 100)) == pytest.approx(50)


def test_partial_overlap_reports_its_width():
    (hit,) = find(TARGET, layer(box(E0 + 90, N0 + 50, E0 + 200, N0 + 70)), "uc")
    assert hit.largura_media_m == pytest.approx(2 * 200 / 60, abs=0.01)  # faixa de 10 x 20 m


def test_geodesic_area_of_one_hectare():
    from dd.core import geodesic_area_ha

    assert geodesic_area_ha(TARGET) == pytest.approx(1.0, rel=2e-3)
