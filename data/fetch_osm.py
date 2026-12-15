"""
Тянет контуры зданий Бишкека из OpenStreetMap через Overpass API.

ЗАПУСКАТЬ НА НОРМАЛЬНОМ ИНТЕРНЕТЕ (не на Wi-Fi хакатона, он может резать).
    python data/fetch_osm.py --out data/buildings.geojson

Если Overpass не отвечает — попробуйте другое зеркало через --endpoint,
или работайте пока на data/demo_buildings.geojson.
"""
import argparse, json, sys, time, urllib.request, urllib.parse, os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CITY

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

QUERY = """
[out:json][timeout:180];
(
  way["building"]({s},{w},{n},{e});
  relation["building"]["type"="multipolygon"]({s},{w},{n},{e});
);
out body geom;
"""


def fetch(endpoint, bbox):
    s, w, n, e = bbox
    q = QUERY.format(s=s, w=w, n=n, e=e)
    data = urllib.parse.urlencode({"data": q}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={"User-Agent": "greenroof-ai/hackbishkek"})
    with urllib.request.urlopen(req, timeout=240) as r:
        return json.loads(r.read().decode())


def to_geojson(osm):
    feats = []
    for el in osm.get("elements", []):
        geom = el.get("geometry")
        if not geom or len(geom) < 4:
            continue
        ring = [[p["lon"], p["lat"]] for p in geom]
        if ring[0] != ring[-1]:
            ring.append(ring[0])
        tags = el.get("tags", {})
        feats.append({
            "type": "Feature",
            "id": f"{el['type']}/{el['id']}",
            "properties": {
                "osm_id": f"{el['type']}/{el['id']}",
                "building": tags.get("building"),
                "roof_shape": tags.get("roof:shape"),       # если есть — это разметка бесплатно
                "levels": tags.get("building:levels"),
                "name": tags.get("name"),
                "source": "osm",
            },
            "geometry": {"type": "Polygon", "coordinates": [ring]},
        })
    return {"type": "FeatureCollection", "features": feats}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/buildings.geojson")
    ap.add_argument("--endpoint", default=None)
    ap.add_argument("--bbox", default=None, help="s,w,n,e")
    a = ap.parse_args()

    bbox = tuple(float(x) for x in a.bbox.split(",")) if a.bbox else CITY["bbox"]
    endpoints = [a.endpoint] if a.endpoint else MIRRORS

    for ep in endpoints:
        try:
            print(f"Запрос к {ep} ...", flush=True)
            osm = fetch(ep, bbox)
            gj = to_geojson(osm)
            os.makedirs(os.path.dirname(a.out), exist_ok=True)
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(gj, f, ensure_ascii=False)
            print(f"Готово: {len(gj['features'])} зданий -> {a.out}")
            tagged = sum(1 for x in gj["features"] if x["properties"].get("roof_shape"))
            print(f"Из них с тегом roof:shape (готовая разметка): {tagged}")
            return
        except Exception as e:
            print(f"  не вышло: {e}", file=sys.stderr)
            time.sleep(3)
    sys.exit("Все зеркала Overpass недоступны. Работайте на data/demo_buildings.geojson.")


if __name__ == "__main__":
    main()
