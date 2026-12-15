"""
Генерирует СИНТЕТИЧЕСКИЙ набор зданий Бишкека, чтобы сайт работал без интернета.

Это НЕ реальные здания. На питче так и говорим, а к среде заменяем
на вывод fetch_osm.py. Правила хакатона синтетику разрешают,
но реальные данные сильнее, поэтому заменить надо.

    python data/make_demo_data.py
"""
import json, math, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CITY

random.seed(42)  # детерминированно: у всех в команде одинаковый демо-набор

LAT0, LON0 = CITY["center"]
M_PER_DEG_LAT = 111320.0
M_PER_DEG_LON = 111320.0 * math.cos(math.radians(LAT0))

KINDS = [
    # (building tag, доля, площадь м2 min/max, этажи min/max, доля плоских крыш)
    ("commercial", 0.22, 600, 4200, 2, 9, 0.93),
    ("retail",     0.16, 900, 9000, 1, 4, 0.95),
    ("office",     0.14, 400, 2600, 3, 12, 0.90),
    ("apartments", 0.26, 350, 1800, 4, 12, 0.80),
    ("school",     0.07, 700, 3000, 2, 4, 0.75),
    ("industrial", 0.08, 800, 7000, 1, 3, 0.88),
    ("house",      0.07, 70,  260,  1, 2, 0.08),
]


def rect(cx, cy, w, h, ang):
    c, s = math.cos(ang), math.sin(ang)
    pts = []
    for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)):
        x, y = dx * c - dy * s, dx * s + dy * c
        pts.append([LON0 + (cx + x) / M_PER_DEG_LON, LAT0 + (cy + y) / M_PER_DEG_LAT])
    pts.append(pts[0])
    return pts


def l_shape(cx, cy, w, h, ang):
    """Г-образный контур: такие чаще встречаются у жилых домов."""
    c, s = math.cos(ang), math.sin(ang)
    raw = [(-w/2, -h/2), (w/2, -h/2), (w/2, 0), (0, 0), (0, h/2), (-w/2, h/2)]
    pts = []
    for dx, dy in raw:
        x, y = dx * c - dy * s, dx * s + dy * c
        pts.append([LON0 + (cx + x) / M_PER_DEG_LON, LAT0 + (cy + y) / M_PER_DEG_LAT])
    pts.append(pts[0])
    return pts


def main(n=140):
    feats = []
    for i in range(n):
        r = random.random()
        acc = 0.0
        for kind, share, amin, amax, lmin, lmax, flat_share in KINDS:
            acc += share
            if r <= acc:
                break
        # ближе к центру — плотнее
        d = abs(random.gauss(0, 1)) * 900
        th = random.uniform(0, 2 * math.pi)
        cx, cy = d * math.cos(th), d * math.sin(th)

        area = random.uniform(amin, amax)
        ratio = random.uniform(1.0, 2.6)
        w = math.sqrt(area * ratio)
        h = area / w
        ang = random.uniform(0, math.pi)

        flat = random.random() < flat_share
        ring = rect(cx, cy, w, h, ang) if (flat or random.random() < 0.5) else l_shape(cx, cy, w, h, ang)

        feats.append({
            "type": "Feature",
            "id": f"demo/{i}",
            "properties": {
                "osm_id": f"demo/{i}",
                "building": kind,
                "levels": str(random.randint(lmin, lmax)),
                "roof_shape": "flat" if flat else random.choice(["gabled", "hipped", "pitched"]),
                "name": None,
                "source": "synthetic",   # честно помечаем
            },
            "geometry": {"type": "Polygon", "coordinates": [ring]},
        })

    gj = {
        "type": "FeatureCollection",
        "note": "СИНТЕТИЧЕСКИЕ данные для офлайн-демо. Заменить на data/buildings.geojson из fetch_osm.py",
        "features": feats,
    }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_buildings.geojson")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(gj, f, ensure_ascii=False)
    flat = sum(1 for x in feats if x["properties"]["roof_shape"] == "flat")
    print(f"{len(feats)} зданий -> {out}  (плоских {flat}, скатных {len(feats)-flat})")


if __name__ == "__main__":
    main()
