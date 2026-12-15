"""
RoofScan — все числа в одном месте.

ПРАВИЛО КОМАНДЫ: ни одно число не выдумываем.
У каждого параметра есть source и verified.
verified=False -> сайт пишет "нужен замер" вместо точной суммы.

Что подтверждаем в среду (это вопросы на интервью и один запрос к API):
  PVOUT_SPECIFIC        -> python data/fetch_solar.py  (PVGIS, бесплатно, без ключа)
  TARIFF_ELEC           -> из счёта за электричество любого БЦ
  FEED_IN_PRICE         -> правила микрогенерации, спросить у энергетиков
  CAPEX_KGS_PER_KWP     -> у поставщика панелей в Бишкеке
  M2_PER_KWP            -> у него же: сколько м2 крыши нужно на 1 кВт
"""
import json, os

CITY = {
    "name": "Бишкек",
    "center": (42.8746, 74.5698),
    "bbox": (42.8200, 74.5000, 42.9300, 74.6800),
}

# --- Солнце -----------------------------------------------------------------
# Удельная выработка: сколько кВт*ч в год даёт 1 кВт установленной мощности.
# Берётся из PVGIS по координатам Бишкека. Запустить data/fetch_solar.py —
# он перезапишет этот файл реальным числом и поставит verified=True.
_SOLAR_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "solar.json")


def _load_pvout():
    try:
        d = json.load(open(_SOLAR_CACHE, encoding="utf-8"))
        return {"value": d["pvout_kwh_per_kwp_year"], "unit": "кВт*ч/(кВт*год)",
                "source": d["source"], "verified": True}
    except Exception:
        return {"value": 1400, "unit": "кВт*ч/(кВт*год)",
                "source": "ЗАГЛУШКА — запустить python data/fetch_solar.py", "verified": False}


PVOUT_SPECIFIC = _load_pvout()

# --- Крыша и установка ------------------------------------------------------
# Сколько м2 крыши реально под панели: вычесть парапеты, вентиляцию, проходы.
USABLE_ROOF_SHARE = {"value": 0.55, "unit": "доля", "source": "ЗАГЛУШКА — спросить монтажника", "verified": False}
# Сколько м2 крыши нужно на 1 кВт. На плоской крыше панели ставят под углом
# с промежутками, поэтому больше, чем площадь самих панелей.
M2_PER_KWP = {"value": 8.0, "unit": "м2/кВт", "source": "ЗАГЛУШКА — спросить поставщика панелей", "verified": False}

# --- Деньги -----------------------------------------------------------------
TARIFF_ELEC_KGS_PER_KWH = {"value": 2.70, "unit": "сом/кВт*ч", "source": "ЗАГЛУШКА — из счёта за электричество", "verified": False}
# Цена, по которой сеть принимает излишки при микрогенерации.
FEED_IN_KGS_PER_KWH = {"value": 1.50, "unit": "сом/кВт*ч", "source": "ЗАГЛУШКА — правила микрогенерации КР", "verified": False}
# Доля выработки, которую здание съедает само. Остальное уходит в сеть.
SELF_CONSUMPTION_SHARE = {"value": 0.70, "unit": "доля", "source": "ЗАГЛУШКА — зависит от графика нагрузки здания", "verified": False}
CAPEX_KGS_PER_KWP = {"value": 70000, "unit": "сом/кВт", "source": "ЗАГЛУШКА — у поставщика панелей в Бишкеке", "verified": False}

# --- Скоринг ----------------------------------------------------------------
W_FLAT = 0.40    # плоская крыша: панели можно поставить под оптимальным углом
W_AREA = 0.35    # площадь -> мощность
W_SHADE = 0.25   # чем плотнее застройка вокруг, тем выше риск затенения
AREA_FULL_SCORE_M2 = 2000
MIN_AREA_M2 = 150
SUITABLE_SCORE = 60


def unverified():
    out = []
    for name, v in globals().items():
        if isinstance(v, dict) and "verified" in v and not v["verified"]:
            out.append({"name": name, "value": v["value"], "unit": v["unit"], "source": v["source"]})
    return out
