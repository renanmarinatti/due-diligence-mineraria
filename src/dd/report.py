"""E3: relatório em PDF e mapa da due diligence de um processo ou de uma poligonal.

O relatório é gerado por script do começo ao fim: análise (núcleo e regras), mapa em
matplotlib e PDF em Typst, que lê os dados de um JSON. Nada é editado à mão, então o mesmo
comando refaz o mesmo relatório.

Uso:
    uv run python -m dd.report 832879/2021          # um processo do SIGMINE de MG
    uv run python -m dd.report area.geojson         # uma poligonal qualquer (EPSG:4674)
"""

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import typst  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from dd import layers, rules  # noqa: E402
from dd.analysis import LAYER_LABELS, Layers, analyze, load_layers  # noqa: E402
from dd.collect import read_manifest  # noqa: E402
from dd.core import utm_crs  # noqa: E402

TEMPLATE = Path("templates/relatorio.typ")
OUT = Path("relatorios")
# Meia largura do mapa. Os vizinhos foram baixados até cerca de 1,1 km de cada registro de
# extração (config/fontes.yaml); o mapa não passa disso para não desenhar área sem dado.
WINDOW_M = 900

# Paleta: o alvo em laranja, o que é de outro titular em azul, UC em verde, água em azul claro.
COLORS = {
    "alvo": "#f47230",
    "direitos_minerarios": "#257de0",
    "ucs": "#00b894",
    "terras_indigenas": "#8e44ad",
    "rios": "#5dade2",
    "massas_dagua": "#aed6f1",
    "cavernas": "#2d3436",
}
CLASS_LABELS = {
    "impedimento": "Impedimento",
    "condicionante": "Condicionante",
    "indicacao": "Indicação",
    "informacao": "Informação",
    "borda": "Só borda",
    "livre": "Sem achado",
}
SOURCES = {
    "sigmine_mg_vizinhos.geojson": "Processos minerários: ANM, SIGMINE",
    "shp_cnuc_2025_08.zip": "Unidades de conservação: MMA, CNUC (agosto de 2025)",
    "funai_terras_indigenas_mg.geojson": "Terras indígenas: FUNAI",
    "canie_cavernas_mg.geojson": "Cavernas: ICMBio/CECAV, CANIE (maio de 2026)",
    "ibge_bc250_drenagem.geojson": "Drenagem: IBGE, BC250 2023 (1:250.000)",
    "ibge_bc250_massa_dagua.geojson": "Massas d'água: IBGE, BC250 2023 (1:250.000)",
}
NOT_VERIFIED = [
    "Relevância das cavernas: o CANIE não a informa; caverna próxima exige estudo.",
    "APP em escala fina: a drenagem de 1:250.000 só indica rio próximo; a faixa real depende "
    "do rio no terreno e da largura dele.",
    "Assentamentos, quilombos e sítios arqueológicos: camadas não consultadas.",
    "Autorização de titular de área onerada: o SIGMINE não informa se existe.",
    "Licença ambiental e licença municipal: fora do escopo.",
]


def load_target(arg: str) -> gpd.GeoDataFrame:
    path = Path(arg)
    if path.suffix in {".geojson", ".json"} and path.exists():
        gdf = gpd.read_file(path).set_crs(layers.CRS, allow_override=True)
        geometry = gdf.geometry.union_all()
        return gpd.GeoDataFrame(
            {"PROCESSO": [path.stem], "FASE": ["poligonal"], "SUBS": [""], "regime": "registro"},
            geometry=[geometry],
            crs=layers.CRS,
        )
    for regime, name in [
        ("registro", "sigmine_mg_registro_extracao.geojson"),
        ("licenciamento", "sigmine_mg_licenciamento.geojson"),
    ]:
        found = layers.processes(layers.RAW / name)
        found = found[found["PROCESSO"] == arg]
        if not found.empty:
            return found.assign(regime=regime)
    raise SystemExit(f"processo {arg} não está nas camadas baixadas de MG")


def draw_map(target: gpd.GeoDataFrame, loaded: Layers, findings, path: Path) -> None:
    crs = utm_crs(target.geometry.iloc[0])
    local = target.to_crs(crs)
    cx, cy = local.geometry.iloc[0].centroid.coords[0]
    window = (cx - WINDOW_M, cy - WINDOW_M, cx + WINDOW_M, cy + WINDOW_M)
    fig, ax = plt.subplots(figsize=(7, 7), dpi=200)
    handles = []

    def clip(name):
        gdf = loaded.by_name[name]
        box = gpd.GeoSeries.from_xy([window[0], window[2]], [window[1], window[3]], crs=crs)
        bounds = box.to_crs(layers.CRS).total_bounds
        return gdf.cx[bounds[0] : bounds[2], bounds[1] : bounds[3]].to_crs(crs)

    ucs = clip("ucs")
    if not ucs.empty:
        ucs.plot(ax=ax, color=COLORS["ucs"], alpha=0.15, edgecolor=COLORS["ucs"], linewidth=0.8)
        handles.append(Patch(facecolor=COLORS["ucs"], alpha=0.3, label="Unidade de conservação"))
    tis = clip("terras_indigenas")
    if not tis.empty:
        tis.plot(ax=ax, color=COLORS["terras_indigenas"], alpha=0.15)
        handles.append(
            Patch(facecolor=COLORS["terras_indigenas"], alpha=0.3, label="Terra indígena")
        )
    water = clip("massas_dagua")
    if not water.empty:
        water.plot(ax=ax, color=COLORS["massas_dagua"], linewidth=0)
        handles.append(Patch(facecolor=COLORS["massas_dagua"], label="Massa d'água (1:250.000)"))
    rivers = clip("rios")
    if not rivers.empty:
        rivers.plot(ax=ax, color=COLORS["rios"], linewidth=1.6)
        handles.append(Line2D([], [], color=COLORS["rios"], lw=1.6, label="Rio (1:250.000)"))
    rights = clip("direitos_minerarios")
    own = target["PROCESSO"].iloc[0]
    rights = rights[rights["ref"] != own]
    if not rights.empty:
        # Sem preenchimento: quando a área inteira está dentro de processos de terceiros, o
        # preenchimento vira fundo e esconde as divisas.
        rights.boundary.plot(ax=ax, color=COLORS["direitos_minerarios"], linewidth=1.3, ls="--")
        frame = (
            gpd.GeoSeries.from_xy([window[0], window[2]], [window[1], window[3]], crs=crs)
            .union_all()
            .envelope
        )
        for row in rights.itertuples():
            visible = row.geometry.intersection(frame)
            if visible.is_empty:
                continue
            point = visible.representative_point()
            ax.annotate(
                f"{row.ref}\n{row.nome.lower()}",
                (point.x, point.y),
                fontsize=6,
                color=COLORS["direitos_minerarios"],
                ha="center",
                bbox={"boxstyle": "round,pad=0.2", "fc": "white", "ec": "none", "alpha": 0.8},
            )
        handles.append(
            Line2D(
                [],
                [],
                color=COLORS["direitos_minerarios"],
                lw=1.3,
                ls="--",
                label="Divisa de outro processo da ANM",
            )
        )
    caves = clip("cavernas")
    if not caves.empty:
        caves.plot(ax=ax, color=COLORS["cavernas"], marker="^", markersize=24)
        handles.append(
            Line2D([], [], color=COLORS["cavernas"], marker="^", lw=0, label="Caverna (CANIE)")
        )
    local.plot(ax=ax, facecolor=COLORS["alvo"], alpha=0.35, edgecolor=COLORS["alvo"], linewidth=2)
    handles.insert(
        0, Patch(facecolor=COLORS["alvo"], alpha=0.5, edgecolor=COLORS["alvo"], label=f"Alvo {own}")
    )

    ax.set_xlim(window[0], window[2])
    ax.set_ylim(window[1], window[3])
    ax.set_aspect("equal")
    ax.tick_params(labelsize=6)
    ax.ticklabel_format(style="plain", useOffset=False)
    ax.set_xlabel(f"E (m), SIRGAS 2000 UTM {crs}", fontsize=7)
    ax.set_ylabel("N (m)", fontsize=7)
    x0, y0 = window[0] + 120, window[1] + 120
    ax.plot([x0, x0 + 500], [y0, y0], color="black", lw=2)
    ax.text(x0 + 250, y0 + 40, "500 m", ha="center", fontsize=7)
    ax.annotate(
        "N",
        xy=(window[2] - 150, window[3] - 120),
        xytext=(window[2] - 150, window[3] - 330),
        arrowprops={"arrowstyle": "-|>", "color": "black"},
        ha="center",
        fontsize=9,
    )
    ax.legend(handles=handles, loc="upper left", fontsize=6.5, framealpha=0.9)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def _br_date(iso: str) -> str:
    return "/".join(reversed(iso.split("-"))) if iso else ""


def _commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        )
        return out.stdout.strip()
    except OSError, subprocess.CalledProcessError:
        return ""


def report_data(target, findings, result) -> dict:
    row = result.iloc[0]
    manifest = read_manifest()
    rows = []
    ordered = findings.assign(_rank=findings["classe"].map(rules.SEVERITY.index)).sort_values(
        ["_rank", "camada"], ascending=[False, True]
    )
    for f in ordered.to_dict("records"):
        if f["classe"] == "borda":
            continue
        name = f.get("nome") if isinstance(f.get("nome"), str) and f.get("nome") else ""
        if f["camada"] in {"rios", "massas_dagua"}:
            parts = [name or "sem nome na base", f.get("tipo", "")]
        elif f["camada"] == "alvo":
            parts = [name]
        else:
            parts = [f.get("ref", ""), name.capitalize(), str(f.get("tipo", "")).lower()]
        what = " · ".join(str(x) for x in parts if x and x == x)
        if f["camada"] == "ucs" and isinstance(f.get("criacao"), str):
            what += f" · criada em {f['criacao'][-4:]}"
        distance = f.get("distancia_m")
        if f["camada"] == "alvo":
            where = ""
        elif distance == 0:
            where = f"sobrepõe {f['fracao_do_alvo'] * 100:.0f}% da área"
        else:
            where = f"a {distance:.0f} m"
        rows.append(
            {
                "classe": CLASS_LABELS[f["classe"]],
                "camada": LAYER_LABELS[f["camada"]],
                "achado": what,
                "onde": where,
                "motivo": f["motivo"],
                "norma": f["norma"] or "",
                "conferir": bool(f["conferir"]),
            }
        )
    edges = findings[findings["classe"] == "borda"]
    return {
        "processo": str(row["PROCESSO"]),
        "fase": str(row.get("FASE", "")),
        "substancia": str(row.get("SUBS", "")),
        "area_ha": f"{row['area_ha']:.2f}".replace(".", ","),
        "veredito": CLASS_LABELS[row["veredito"]],
        "achados": rows,
        "bordas": len(edges),
        "fontes": [
            {"fonte": label, "data": _br_date(manifest.get(name, {}).get("coletado_em", ""))}
            for name, label in SOURCES.items()
        ],
        "nao_verificado": NOT_VERIFIED,
        "tolerancias": rules.load()["tolerancia_m"],
        "gerado_em": date.today().strftime("%d/%m/%Y"),
        "versao": _commit(),
    }


def build(arg: str) -> Path:
    target = load_target(arg)
    loaded = load_layers()
    findings, result = analyze(target, loaded, rules.load(), regime=target["regime"].iloc[0])
    slug = str(target["PROCESSO"].iloc[0]).replace("/", "-")
    folder = OUT / slug
    folder.mkdir(parents=True, exist_ok=True)
    draw_map(target, loaded, findings, folder / "mapa.png")
    data = report_data(target, findings, result)
    (folder / "dados.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    (folder / "relatorio.typ").write_text(TEMPLATE.read_text(encoding="utf-8"), "utf-8")
    pdf = folder / f"due-diligence-{slug}.pdf"
    typst.compile(str(folder / "relatorio.typ"), output=str(pdf))
    return pdf


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else "832879/2021"))
