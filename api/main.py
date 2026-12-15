"""
GreenRoof AI — API и сайт в одном сервисе.

    uvicorn api.main:app --reload --port 8000

Скор уже посчитан в roofscan.db (tools/build_db.py), здесь только отдаём.
"""
import json, os, sqlite3
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.environ.get("ROOFSCAN_DB", os.path.join(ROOT, "roofscan.db"))
WEB = os.path.join(ROOT, "web")

app = FastAPI(title="RoofScan", version="0.2")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def conn():
    if not os.path.exists(DB):
        raise HTTPException(500, "Базы нет. Запустите: python tools/build_db.py")
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


@app.get("/api/meta")
def meta():
    c = conn()
    m = {r["k"]: r["v"] for r in c.execute("SELECT * FROM meta")}
    m["unverified_inputs"] = json.loads(m.get("unverified_inputs", "[]"))
    try:
        m["model_metrics"] = json.load(open(os.path.join(ROOT, "model", "metrics.json"), encoding="utf-8"))
    except Exception:
        m["model_metrics"] = None
    c.close()
    return m


@app.get("/api/buildings")
def buildings(suitable_only: bool = False, limit: int = 2000):
    c = conn()
    q = "SELECT id,name,kind,lon,lat,area_m2,roof_type,roof_prob,kwp,score,suitable,geometry FROM buildings"
    if suitable_only:
        q += " WHERE suitable=1"
    q += " ORDER BY score DESC LIMIT ?"
    feats = []
    for r in c.execute(q, (limit,)):
        feats.append({
            "type": "Feature",
            "id": r["id"],
            "properties": {k: r[k] for k in
                           ("id", "name", "kind", "area_m2", "roof_type", "roof_prob", "kwp", "score", "suitable")},
            "geometry": json.loads(r["geometry"]),
        })
    c.close()
    return {"type": "FeatureCollection", "features": feats}


@app.get("/api/buildings/{bid:path}")
def building(bid: str):
    c = conn()
    r = c.execute("SELECT * FROM buildings WHERE id=?", (bid,)).fetchone()
    c.close()
    if not r:
        raise HTTPException(404, "Здание не найдено")
    d = dict(r)
    d["geometry"] = json.loads(d["geometry"])
    return d


@app.get("/healthz")
def healthz():
    return {"ok": os.path.exists(DB)}


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
