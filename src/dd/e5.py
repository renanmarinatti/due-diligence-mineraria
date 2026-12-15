"""E5: figuras do texto do case, a partir dos resultados da E4.

- e5_veredito.png: veredito por regime, em barras de 100%;
- e5_canastra.png: os processos dentro do Parque Nacional da Serra da Canastra;
- e5_rio.png e capa.png: licenciamentos de areia no leito de um rio, com a drenagem.

Uso: uv run python -m dd.e5 (depois de dd.e4)
"""

from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from shapely.geometry import box  # noqa: E402

from dd import layers  # noqa: E402

INTERIM = Path("data/interim")
FIGURES = Path("docs/figuras")
UTM_23S = "EPSG:31983"
INK, INK_SOFT, GRID = "#1f1f1f", "#3d3d3d", "#ececec"
ACCENT = "#f47230"
WATER = "#257de0"

# Veredito é ordinal: dois cinzas para "nada a pesar" e uma rampa de azul, do mais leve ao
# mais grave. O degrau mais claro da rampa (250) ainda contrasta com o fundo branco.
CLASSES = [
    ("livre", "Livre", "#d9d9d9"),
    ("borda", "Só borda", "#b0b0b0"),
    ("informacao", "Informação", "#84b9f3"),
    ("indicacao", "Indicação (possível APP)", "#338ced"),
    ("condicionante", "Condicionante", "#1b64be"),
    ("impedimento", "Impedimento", "#0e3d7e"),
]
REGIMES = [("registro", "Registro de extração"), ("licenciamento", "Licenciamento")]


def _style(ax) -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=INK_SOFT, length=0)


def verdict_chart(result: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9, 3.1), dpi=130)
    for row, (regime, label) in enumerate(REGIMES):
        part = result[result["regime"] == regime]["veredito"]
        total, left = len(part), 0.0
        for key, _, color in CLASSES:
            share = (part == key).sum() / total
            ax.barh(row, share, left=left, color=color, edgecolor="white", linewidth=2, height=0.6)
            if share >= 0.04:
                text_color = "white" if key in ("condicionante", "impedimento") else INK
                ax.text(
                    left + share / 2,
                    row,
                    f"{share:.0%}",
                    ha="center",
                    va="center",
                    fontsize=9,
                    color=text_color,
                )
            left += share
        blocked = int((part == "impedimento").sum())
        ax.text(
            1.01,
            row,
            f"{blocked} impedimento{'s' if blocked != 1 else ''}",
            ha="left",
            va="center",
            fontsize=8,
            color=INK_SOFT,
        )
        ax.text(
            -0.01,
            row,
            f"{label}\n{total:,} processos".replace(",", "."),
            ha="right",
            va="center",
            fontsize=9,
            color=INK,
        )
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.5, 1.5)
    ax.set_yticks([])
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    _style(ax)
    ax.spines["bottom"].set_color(GRID)
    handles = [Patch(color=color, label=name) for _, name, color in CLASSES]
    ax.legend(
        handles=handles,
        ncol=3,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.18),
        frameon=False,
        fontsize=8,
    )
    ax.set_title(
        "Veredito por processo, classe mais grave entre os achados (MG, dezembro de 2026)",
        loc="left",
        fontsize=10,
        color=INK,
    )
    fig.savefig(FIGURES / "e5_veredito.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _scale_bar(ax, extent, length_m: int, label: str) -> None:
    x0 = extent[0] + 0.05 * (extent[1] - extent[0])
    y0 = extent[2] + 0.05 * (extent[3] - extent[2])
    ax.plot([x0, x0 + length_m], [y0, y0], color=INK, lw=2)
    ax.text(
        x0 + length_m / 2,
        y0 + 0.012 * (extent[3] - extent[2]),
        label,
        ha="center",
        fontsize=8,
        color=INK,
    )


def canastra_map(findings: pd.DataFrame, targets: gpd.GeoDataFrame) -> None:
    ucs = layers.cnuc()
    park = ucs[ucs["nome"].str.contains("SERRA DA CANASTRA", case=False)]
    park = park[park["categoria"].str.contains("Parque", case=False)].to_crs(UTM_23S)
    inside = findings[
        (findings["classe"] == "impedimento")
        & findings["nome"].str.contains("SERRA DA CANASTRA", case=False, na=False)
    ]["PROCESSO"].unique()
    xmin, ymin, xmax, ymax = park.total_bounds
    pad = 8_000
    extent = (xmin - pad, xmax + pad, ymin - pad, ymax + pad)
    window = gpd.GeoDataFrame(geometry=[box(*extent[::2], *extent[1::2])], crs=UTM_23S)
    local = targets.to_crs(UTM_23S)
    local = local[local.intersects(window.geometry.iloc[0])]

    fig, ax = plt.subplots(figsize=(8, 6.4), dpi=130)
    park.plot(ax=ax, facecolor="#eef5e9", edgecolor="#4f7a3a", linewidth=1)
    others = local[~local["PROCESSO"].isin(inside)]
    others.plot(ax=ax, facecolor="none", edgecolor="#9a9a9a", linewidth=0.6)
    local[local["PROCESSO"].isin(inside)].plot(
        ax=ax, facecolor=ACCENT, edgecolor=INK, linewidth=0.4
    )
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_aspect("equal")
    ax.set_axis_off()
    _scale_bar(ax, extent, 10_000, "10 km")
    handles = [
        Patch(facecolor="#eef5e9", edgecolor="#4f7a3a", label="Parque Nacional (polígono do CNUC)"),
        Patch(
            facecolor=ACCENT, edgecolor=INK, label=f"Processo de agregado dentro ({len(inside)})"
        ),
        Patch(facecolor="none", edgecolor="#9a9a9a", label="Outros processos de agregado"),
    ]
    ax.legend(
        handles=handles,
        loc="upper left",
        frameon=True,
        framealpha=0.9,
        fontsize=8,
        edgecolor="none",
    )
    ax.set_title(
        "Serra da Canastra: 33 dos 54 impedimentos do estado numa UC só",
        loc="left",
        fontsize=10,
        color=INK,
    )
    fig.savefig(FIGURES / "e5_canastra.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def river_map(targets: gpd.GeoDataFrame, cover: bool = False) -> None:
    # O trecho com mais licenciamentos que têm rio dentro da área (E4): areia do leito.
    region = box(-44.80, -20.00, -44.60, -19.80)
    rivers = layers.rivers()
    rivers = rivers[rivers.intersects(region)].to_crs(UTM_23S)
    local = targets[targets.intersects(region)].to_crs(UTM_23S)
    sand = local[local["SUBS"] == "AREIA"]
    cx, cy = sand.geometry.union_all().centroid.coords[0]
    half_w, half_h = (9_000, 5_625) if cover else (7_000, 5_000)
    extent = (cx - half_w, cx + half_w, cy - half_h, cy + half_h)

    if cover:
        fig = plt.figure(figsize=(12, 7.5), dpi=100)
        ax = fig.add_axes([0, 0, 1, 1])
    else:
        fig, ax = plt.subplots(figsize=(8, 5.8), dpi=130)
    rivers.plot(ax=ax, color=WATER, linewidth=1.4 if cover else 1)
    local[local["SUBS"] != "AREIA"].plot(ax=ax, facecolor="none", edgecolor="#9a9a9a", lw=0.6)
    sand.plot(ax=ax, facecolor=ACCENT, edgecolor="white", linewidth=0.5, alpha=0.9)
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_aspect("equal")
    ax.set_axis_off()
    if cover:
        fig.savefig(FIGURES / "capa.png", dpi=100, facecolor="white")
        plt.close(fig)
        return
    names = rivers[rivers["nome"].fillna("").str.strip() != ""]
    names = names[names.intersects(box(extent[0], extent[2], extent[1], extent[3]))]
    title_river = names["nome"].value_counts().index[0] if not names.empty else "um rio"
    _scale_bar(ax, extent, 2_000, "2 km")
    handles = [
        Patch(facecolor=ACCENT, edgecolor="white", label="Licenciamento de areia"),
        Patch(facecolor="none", edgecolor="#9a9a9a", label="Outros processos de agregado"),
        plt.Line2D([], [], color=WATER, lw=1, label="Drenagem (IBGE, 1:250.000)"),
    ]
    ax.legend(
        handles=handles,
        loc="upper left",
        frameon=True,
        framealpha=0.9,
        fontsize=8,
        edgecolor="none",
    )
    ax.set_title(
        f"Areia de leito: licenciamentos ao longo do {title_river}",
        loc="left",
        fontsize=10,
        color=INK,
    )
    fig.savefig(FIGURES / "e5_rio.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    result = pd.read_csv(INTERIM / "e4_veredito.csv")
    findings = pd.read_csv(INTERIM / "e4_achados.csv", low_memory=False)
    targets = pd.concat(
        [
            layers.processes(layers.RAW / "sigmine_mg_registro_extracao.geojson"),
            layers.processes(layers.RAW / "sigmine_mg_licenciamento.geojson"),
        ],
        ignore_index=True,
    )
    targets = gpd.GeoDataFrame(targets, geometry="geometry", crs=layers.CRS)
    verdict_chart(result)
    canastra_map(findings, targets)
    river_map(targets)
    river_map(targets, cover=True)
    print("figuras em", FIGURES)


if __name__ == "__main__":
    main()
