"""Descarga límites departamentales ADM1 de Bolivia desde geoBoundaries.
Fuente: https://www.geoboundaries.org/ · API pública, sin API key.
Ejecutar una vez con Internet para disponer del mapa local/offline.
"""
import json
from pathlib import Path
from urllib.request import Request, urlopen

API = "https://www.geoboundaries.org/api/current/gbOpen/BOL/ADM1/"
OUT = Path(__file__).resolve().parents[2] / "public" / "assets" / "geo" / "bolivia_adm1.geojson"

def get_json(url: str):
    request = Request(url, headers={"User-Agent": "FuelAI-Academic-Project/1.0"})
    with urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))

def main():
    metadata = get_json(API)
    url = metadata.get("simplifiedGeometryGeoJSON") or metadata.get("gjDownloadURL")
    if not url:
        raise SystemExit("geoBoundaries no devolvió un enlace GeoJSON ADM1.")
    geojson = get_json(url)
    features = geojson.get("features", [])
    if len(features) != 9:
        raise SystemExit(f"Se esperaban 9 departamentos ADM1; se recibieron {len(features)}. No se guardó el archivo.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(geojson, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    metadata_path = OUT.with_name("bolivia_adm1_metadata.json")
    safe_metadata = {key: metadata.get(key) for key in ("boundaryID", "boundaryYearRepresented", "boundarySource", "boundaryLicense", "boundaryType")}
    metadata_path.write_text(json.dumps(safe_metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Guardado: {OUT}")
    print(f"Features: {len(features)} · Fuente: geoBoundaries · Año: {metadata.get('boundaryYearRepresented','no especificado')}")

if __name__ == "__main__":
    main()
