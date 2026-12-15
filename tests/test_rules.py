import pandas as pd
import pytest

from dd import rules

CONFIG = rules.load()


def hit(camada, tipo="", distancia=0.0, area=0.0, largura=0.0, categoria=None, regime="registro"):
    h = {"camada": camada, "ref": "r", "nome": "n", "tipo": tipo, "distancia_m": distancia}
    h["regime"] = regime
    h |= {"area_sobreposta_m2": area, "fracao_do_alvo": 0.0, "largura_media_m": largura}
    if categoria:
        h["categoria"] = categoria
    return h


def rule_of(h):
    return rules.classify_hit(h, CONFIG)["regra"]


def test_every_rule_is_well_formed():
    classes = set(rules.SEVERITY)
    for rule in CONFIG["regras"]:
        assert rule["classe"] in classes
        assert rule["camada"] in CONFIG["busca_m"]
        assert rule["norma"], rule["id"]
        assert set(rule.get("regime", [])) <= {"registro", "licenciamento"}, rule["id"]
        if "distancia_max_m" in rule:
            assert rule["distancia_max_m"] <= CONFIG["busca_m"][rule["camada"]], rule["id"]


def test_sliver_below_layer_tolerance_is_edge_not_interference():
    assert rule_of(
        hit("direitos_minerarios", "AUTORIZAÇÃO DE PESQUISA", area=27, largura=0.05)
    ) == ("borda")
    assert rule_of(hit("direitos_minerarios", "AUTORIZAÇÃO DE PESQUISA", area=27, largura=2)) == (
        "dm-onerada"
    )
    # a mesma faixa de 3,9 m é interferência entre processos e borda contra uma UC
    assert rule_of(hit("ucs", "Proteção Integral", area=177, largura=3.9)) == "borda"


def test_rights_rule_depends_on_the_target_regime():
    research = "AUTORIZAÇÃO DE PESQUISA"
    assert rule_of(hit("direitos_minerarios", research, area=500, largura=20)) == "dm-onerada"
    licensing = hit("direitos_minerarios", research, area=500, largura=20, regime="licenciamento")
    assert rule_of(licensing) == "dm-onerada-licenciamento"
    # regra sem `regime` vale para os dois
    licensing["tipo"] = "DISPONIBILIDADE"
    assert rule_of(licensing) == "dm-disponibilidade"


def test_later_title_over_target_is_information_not_encumbrance():
    later = hit("direitos_minerarios", "AUTORIZAÇÃO DE PESQUISA", area=500, largura=20)
    later["posterior"] = True
    assert rule_of(later) == "dm-posterior"
    later["regime"] = "licenciamento"
    assert rule_of(later) == "dm-posterior"


def test_process_order_and_later_marking():
    from dd.analysis import mark_later, process_order

    assert process_order("832879/2021") < process_order("100/2022")
    assert process_order("830746/1980") < process_order("832879/2021")
    assert process_order("talhao-norte") is None
    hits = pd.DataFrame(
        {
            "PROCESSO": ["832879/2021", "832879/2021", "talhao-norte", "832879/2021"],
            "camada": ["direitos_minerarios"] * 3 + ["ucs"],
            "ref": ["830746/1980", "832900/2021", "830746/1980", "9999/2030"],
        }
    )
    assert mark_later(hits, "PROCESSO")["posterior"].tolist() == [False, True, False, False]


def test_touching_with_no_area_is_edge():
    assert rule_of(hit("terras_indigenas", "Regularizada", area=0)) == "borda"


@pytest.mark.parametrize(
    ("tipo", "categoria", "expected"),
    [
        ("Proteção Integral", "Parque", "uc-protecao-integral"),
        ("Uso Sustentável", "Reserva Extrativista", "uc-resex"),
        ("Uso Sustentável", "Reserva Particular do Patrimônio Natural", "uc-rppn"),
        ("Uso Sustentável", "Área de Proteção Ambiental", "uc-uso-sustentavel"),
    ],
)
def test_protected_areas_by_group_and_category(tipo, categoria, expected):
    assert rule_of(hit("ucs", tipo, area=5000, largura=30, categoria=categoria)) == expected


def test_nearby_protected_area_is_information():
    assert rule_of(hit("ucs", "Proteção Integral", distancia=1500)) == "uc-entorno"


def test_first_matching_rule_wins():
    assert rule_of(hit("direitos_minerarios", "DISPONIBILIDADE", area=9e3, largura=40)) == (
        "dm-disponibilidade"
    )
    assert rule_of(hit("direitos_minerarios", "CONCESSÃO DE LAVRA", area=9e3, largura=40)) == (
        "dm-onerada"
    )


def test_cave_within_influence_area():
    found = rules.classify_hit(hit("cavernas", distancia=200), CONFIG)
    assert found["classe"] == "condicionante"
    assert found["conferir"] is True


def test_target_area_uses_two_decimals_like_the_registry():
    targets = pd.DataFrame(
        {
            "PROCESSO": ["a", "b", "c"],
            "area_ha": [5.0049, 5.006, 3.726],
            "area_registrada_ha": [5.0, 5.01, 5.0],
        }
    )
    found = rules.target_findings(targets, CONFIG)
    assert set(found.loc[found["regra"] == "alvo-area", "PROCESSO"]) == {"b"}
    assert set(found.loc[found["regra"] == "alvo-area-divergente", "PROCESSO"]) == {"c"}


def test_verdict_is_the_worst_class_and_free_when_nothing_found():
    findings = pd.DataFrame(
        {"PROCESSO": ["a", "a", "b"], "classe": ["borda", "impedimento", "indicacao"]}
    )
    got = rules.verdict(findings, pd.Series(["a", "b", "c"]))
    assert list(got) == ["impedimento", "indicacao", "livre"]
