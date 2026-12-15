"""Признаки здания для классификатора «плоская / скатная крыша»."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"))
import geo

BUILDING_KINDS = ["commercial", "retail", "office", "apartments", "school",
                  "industrial", "warehouse", "house", "yes", "other"]

FEATURE_NAMES = (
    ["area_log", "compactness", "rect_fill", "levels", "n_vertices", "elongation"]
    + [f"kind_{k}" for k in BUILDING_KINDS]
)


def _kind(tag):
    t = (tag or "yes").lower()
    return t if t in BUILDING_KINDS else "other"


def extract(feature):
    """GeoJSON Feature -> (вектор признаков, словарь с человекочитаемыми значениями)."""
    import math
    ring = feature["geometry"]["coordinates"][0]
    area = geo.polygon_area_m2(ring)
    comp = geo.compactness(ring)
    fill = geo.rect_fill(ring)
    props = feature.get("properties", {})
    try:
        levels = float(props.get("levels") or 0)
    except (TypeError, ValueError):
        levels = 0.0
    nv = max(0, len(ring) - 1)

    lon0, lat0 = geo.centroid(ring)
    pts = [geo.to_meters(p[0], p[1], lon0, lat0) for p in ring]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    w = max(1e-6, max(xs) - min(xs))
    h = max(1e-6, max(ys) - min(ys))
    elong = max(w, h) / min(w, h)

    kind = _kind(props.get("building"))
    vec = [math.log10(max(area, 1.0)), comp, fill, levels, nv, min(elong, 6.0)]
    vec += [1.0 if kind == k else 0.0 for k in BUILDING_KINDS]

    human = {"area_m2": round(area, 1), "compactness": round(comp, 3),
             "rect_fill": round(fill, 3), "levels": levels,
             "n_vertices": nv, "elongation": round(elong, 2), "kind": kind,
             "lon": lon0, "lat": lat0}
    return vec, human


def label_from_tag(feature):
    """1 = плоская, 0 = скатная, None = метки нет."""
    rs = (feature.get("properties", {}).get("roof_shape") or "").lower()
    if not rs:
        return None
    if rs in ("flat",):
        return 1
    if rs in ("gabled", "hipped", "pitched", "pyramidal", "skillion", "half-hipped",
              "gambrel", "mansard", "round", "dome", "onion"):
        return 0
    return None
