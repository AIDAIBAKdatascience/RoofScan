"""
Тянет удельную выработку солнца для Бишкека из PVGIS.

PVGIS — бесплатный сервис Еврокомиссии, работает по всему миру, ключ не нужен.
    python data/fetch_solar.py

Кладёт data/solar.json, после этого config.py сам подхватит реальное число
и пометит параметр подтверждённым.
"""
import json, os, sys, urllib.request, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CITY

API = "https://re.jrc.ec.europa.eu/api/v5_2/PVcalc"


def main():
    lat, lon = CITY["center"]
    q = urllib.parse.urlencode({
        "lat": lat, "lon": lon,
        "peakpower": 1,        # 1 кВт -> получаем удельную выработку
        "loss": 14,            # типовые системные потери, %
        "mountingplace": "building",
        "optimalangles": 1,    # PVGIS сам подберёт оптимальный угол
        "outputformat": "json",
    })
    url = f"{API}?{q}"
    print(f"Запрос к PVGIS для {CITY['name']} ({lat}, {lon}) ...")
    with urllib.request.urlopen(url, timeout=60) as r:
        d = json.loads(r.read().decode())

    tot = d["outputs"]["totals"]["fixed"]
    out = {
        "city": CITY["name"], "lat": lat, "lon": lon,
        "pvout_kwh_per_kwp_year": round(tot["E_y"], 1),
        "optimal_tilt_deg": d["inputs"]["mounting_system"]["fixed"]["slope"]["value"],
        "optimal_azimuth_deg": d["inputs"]["mounting_system"]["fixed"]["azimuth"]["value"],
        "system_loss_pct": d["inputs"]["pv_module"]["system_loss"],
        "source": f"PVGIS v5.2 (JRC, Еврокомиссия), запрос по координатам {lat}, {lon}",
    }
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "solar.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"\nЗаписано в {path}. Теперь перезапустите tools/build_db.py")


if __name__ == "__main__":
    main()
