"""Baixa as fontes do case para data/raw/ e registra cada arquivo no manifesto.

Três tipos de fonte, em config/fontes.yaml:
- `arquivos`: arquivo fixo (o CNUC), conferido pelo tamanho que o servidor informa;
- `camadas`: camada de serviço de mapa inteira, ou recortada por um retângulo;
- `recortes`: camada lida só em volta de cada processo-alvo. Os retângulos dos processos, com
  margem, são fundidos quando se tocam, para não pedir a mesma área duas vezes; as feições que
  aparecem em dois retângulos entram uma vez só.

O manifesto guarda fonte, data, tamanho e SHA-256: de onde veio cada arquivo e com que hash.
Coleta idempotente: o que já está no manifesto e em disco não é baixado de novo; para
atualizar, apague o arquivo.

Uso: uv run python -m dd.collect
"""

import csv
import hashlib
import json
import zipfile
from datetime import date
from pathlib import Path

import requests
import yaml
from shapely.geometry import box, shape
from shapely.ops import unary_union

from dd.services import FETCHERS, HEADERS, feature_key

SOURCES = Path("config/fontes.yaml")
RAW = Path("data/raw")
INTERIM = Path("data/interim")
MANIFEST = RAW / "manifesto.csv"
FIELDS = ["arquivo", "fonte", "coletado_em", "bytes", "sha256"]


def file_hash(path: Path, algorithm: str = "sha256") -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_manifest(path: Path = MANIFEST) -> dict[str, dict]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {row["arquivo"]: row for row in csv.DictReader(f)}


def write_manifest(rows: dict[str, dict], path: Path = MANIFEST) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows.values(), key=lambda r: r["arquivo"]))


def safe_extract(archive: Path, target: Path) -> list[Path]:
    """Descompacta o ZIP e falha se algum caminho interno sair de target."""
    root = target.resolve()
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not (root / name).resolve().is_relative_to(root):
                raise RuntimeError(f"{archive.name}: caminho fora do destino: {name}")
        z.extractall(root)
        return [root / name for name in z.namelist() if not name.endswith("/")]


def download(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    with requests.get(url, headers=HEADERS, stream=True, timeout=600) as r:
        r.raise_for_status()
        expected = int(r.headers.get("Content-Length", 0))
        with partial.open("wb") as f:
            for block in r.iter_content(1 << 20):
                f.write(block)
    got = partial.stat().st_size
    if expected and got != expected:
        partial.unlink()
        raise RuntimeError(f"{path.name}: {got} bytes, o servidor informa {expected}")
    partial.replace(path)


def save(features: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    collection = {"type": "FeatureCollection", "features": features}
    partial = path.with_name(path.name + ".part")
    partial.write_text(json.dumps(collection, ensure_ascii=False), encoding="utf-8")
    partial.replace(path)


def merged_boxes(features: list[dict], margin: float) -> list[list[float]]:
    """Retângulos dos alvos com margem, fundidos quando se tocam."""
    boxes = [box(*shape(f["geometry"]).buffer(0).bounds).buffer(margin) for f in features]
    union = unary_union(boxes)
    parts = getattr(union, "geoms", [union])
    return [[round(v, 6) for v in p.bounds] for p in parts]


def _record(manifest: dict, path: Path, source: str) -> None:
    manifest[path.name] = {
        "arquivo": path.name,
        "fonte": source,
        "coletado_em": date.today().isoformat(),
        "bytes": path.stat().st_size,
        "sha256": file_hash(path),
    }
    write_manifest(manifest)


def _done(manifest: dict, path: Path) -> bool:
    return path.exists() and path.name in manifest


def collect(config: dict) -> dict[str, dict]:
    manifest = read_manifest()
    for item in config.get("arquivos", []):
        path = RAW / item["arquivo"]
        if not _done(manifest, path):
            print(f"baixando {item['arquivo']}")
            download(item["url"], path)
            _record(manifest, path, item["url"])
        if item.get("extrair"):
            extracted = safe_extract(path, INTERIM / path.stem)
            print(
                f"{item['arquivo']}: {path.stat().st_size / 1e6:.1f} MB, {len(extracted)} arquivos"
            )

    for layer in config.get("camadas", []):
        path = RAW / layer["arquivo"]
        if _done(manifest, path):
            continue
        print(f"baixando {layer['arquivo']}")
        features = FETCHERS[layer["tipo"]](layer)
        save(features, path)
        _record(
            manifest, path, f"{layer['url']} {layer.get('camada', '')} {layer.get('filtro', '')}"
        )
        print(f"{layer['arquivo']}: {len(features)} feições, {path.stat().st_size / 1e6:.1f} MB")

    cuts = config.get("recortes")
    if cuts:
        targets = json.loads((RAW / cuts["alvos"]).read_text(encoding="utf-8"))["features"]
        boxes = merged_boxes(targets, cuts["margem_graus"])
        print(f"recortes: {len(targets)} alvos em {len(boxes)} retângulos")
        for layer in cuts["camadas"]:
            path = RAW / layer["arquivo"]
            if _done(manifest, path):
                continue
            print(f"baixando {layer['arquivo']}")
            found: dict[str, dict] = {}
            for i, bbox in enumerate(boxes, 1):
                for f in FETCHERS[layer["tipo"]](layer, bbox):
                    found.setdefault(feature_key(f, layer.get("chave")), f)
                if i % 100 == 0:
                    print(f"  {i}/{len(boxes)} retângulos, {len(found)} feições")
            save(list(found.values()), path)
            source = f"{layer['url']} {layer.get('camada', '')} recorte de {cuts['alvos']}"
            _record(manifest, path, source)
            print(f"{layer['arquivo']}: {len(found)} feições, {path.stat().st_size / 1e6:.1f} MB")
    return manifest


if __name__ == "__main__":
    collect(yaml.safe_load(SOURCES.read_text(encoding="utf-8")))
