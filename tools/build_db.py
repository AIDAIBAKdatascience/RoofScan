"""
Весь пайплайн за один запуск: geojson -> модель -> скоринг -> SQLite.

    python tools/build_db.py --input data/demo_buildings.geojson
    python tools/build_db.py --input data/buildings.geojson   # когда появятся реальные

Скор считается ЗАРАНЕЕ и лежит в базе. При клике на карте ничего не считается,
иначе демо будет тормозить перед жюри.
"""
import argparse, json, os, sqlite3, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "model"))
sys.path.insert(0, os.path.join(ROOT, "data"))

import config as C
import geo
from predict import predict
from score import score_building

SCHEMA = """
DROP TABLE IF EXISTS buildings;
CREATE TABLE buildings (
  id TEXT PRIMARY KEY,
  name TEXT, kind TEXT, levels REAL,
  lon REAL, lat REAL,
  area_m2 REAL, compactness REAL, rect_fill REAL,
  roof_type TEXT, roof_prob REAL, roof_source TEXT,
  shading REAL, shading_source TEXT,
  score REAL, suitable INTEGER, why TEXT,
  kwp REAL, annual_kwh REAL, self_kwh REAL, surplus_kwh REAL,
  annual_kgs REAL, capex_kgs REAL, payback_years REAL,
  needs_measurement INTEGER,
  geometry TEXT, data_source TEXT
);
CREATE INDEX idx_score ON buildings(score DESC);
DROP TABLE IF EXISTS meta;
CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/demo_buildings.geojson")
    ap.add_argument("--db", default="roofscan.db")
    ap.add_argument("--radius", type=float, default=300.0)
    a = ap.parse_args()

    gj = json.load(open(a.input, encoding="utf-8"))
    feats = gj["features"]
    print(f"Загружено {len(feats)} зданий из {a.input}")

    rows = []
    for f in feats:
        p_flat, src, h = predict(f)
        if h["area_m2"] < C.MIN_AREA_M2:
            continue
        rows.append({"f": f, "p": p_flat, "src": src, "h": h,
                     "lon": h["lon"], "lat": h["lat"], "area_m2": h["area_m2"]})
    print(f"После фильтра по площади ≥ {C.MIN_AREA_M2} м²: {len(rows)}")

    print("Считаю плотность застройки вокруг (риск затенения)...")
    dens = geo.built_density(rows, radius_m=a.radius)

    con = sqlite3.connect(a.db)
    con.executescript(SCHEMA)
    synthetic = 0
    for r, d in zip(rows, dens):
        f, h = r["f"], r["h"]
        sc = score_building(r["p"], h["area_m2"], d)
        props = f.get("properties", {})
        if props.get("source") == "synthetic":
            synthetic += 1
        con.execute("""INSERT OR REPLACE INTO buildings VALUES
            (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            f.get("id") or props.get("osm_id"),
            props.get("name"), h["kind"], h["levels"],
            h["lon"], h["lat"],
            round(h["area_m2"], 1), h["compactness"], h["rect_fill"],
            "flat" if r["p"] >= 0.5 else "pitched", round(r["p"], 3), r["src"],
            round(d, 3), "built_density_300m",
            sc["score"], 1 if sc["suitable"] else 0, sc["why"],
            sc["kwp"], sc["annual_kwh"], sc["self_kwh"], sc["surplus_kwh"],
            sc["annual_kgs"], sc["capex_kgs"], sc["payback_years"],
            1 if sc["needs_measurement"] else 0,
            json.dumps(f["geometry"]), props.get("source", "osm"),
        ))

    meta = {
        "input": a.input,
        "n_buildings": str(len(rows)),
        "n_synthetic": str(synthetic),
        "model_present": str(os.path.exists(os.path.join(ROOT, "model", "roof_model.pkl"))),
        "shading_radius_m": str(a.radius),
        "pvout_specific": json.dumps(C.PVOUT_SPECIFIC, ensure_ascii=False),
        "unverified_inputs": json.dumps(C.unverified(), ensure_ascii=False),
    }
    for k, v in meta.items():
        con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (k, v))
    con.commit()

    top = con.execute("SELECT id, kind, area_m2, score, kwp FROM buildings ORDER BY score DESC LIMIT 5").fetchall()
    con.close()
    print(f"\nЗаписано в {a.db}. Синтетических зданий: {synthetic}")
    print("Топ-5 по скору:")
    for t in top:
        print(f"  {t[0]:>10}  {t[1]:<12} {t[2]:>8.0f} м²  скор {t[3]:>5}  {t[4]:>6.1f} кВт")


if __name__ == "__main__":
    main()
