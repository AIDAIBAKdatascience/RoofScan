"""
Скор пригодности крыши под солнечные панели и расчёт денег.

Все входы в config.py, у каждого source и verified.
Пока вход не подтверждён — needs_measurement=True, и сайт пишет «нужен замер».
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import config as C


def suitability(p_flat, area_m2, shading):
    """shading 0..1: доля площади вокруг, занятая зданиями. Больше -> хуже."""
    area_c = min(1.0, area_m2 / C.AREA_FULL_SCORE_M2)
    s = C.W_FLAT * p_flat + C.W_AREA * area_c + C.W_SHADE * (1.0 - shading)
    return round(100 * s, 1), {
        "flat": round(100 * C.W_FLAT * p_flat, 1),
        "area": round(100 * C.W_AREA * area_c, 1),
        "shade": round(100 * C.W_SHADE * (1.0 - shading), 1),
    }


def why(p_flat, area_m2, shading):
    bits = [
        "плоская кровля, угол панелей можно выбрать" if p_flat >= 0.6
        else ("скатная кровля, угол задан скатом" if p_flat < 0.4 else "тип кровли неясен"),
        f"площадь {int(area_m2)} м²",
        "плотная застройка вокруг, возможно затенение" if shading > 0.45
        else "соседних зданий мало, затенение маловероятно",
    ]
    return ", ".join(bits)


def capacity_kwp(area_m2):
    usable = area_m2 * C.USABLE_ROOF_SHARE["value"]
    return usable / C.M2_PER_KWP["value"]


def energy(area_m2, shading):
    """Годовая выработка, кВт*ч. Затенение срезает часть."""
    kwp = capacity_kwp(area_m2)
    loss = 1.0 - 0.25 * max(0.0, shading - 0.3)   # грубая поправка на затенение
    return kwp * C.PVOUT_SPECIFIC["value"] * max(0.6, loss), kwp


def savings(area_m2, shading):
    kwh, kwp = energy(area_m2, shading)
    own = kwh * C.SELF_CONSUMPTION_SHARE["value"]
    surplus = kwh - own
    # Сеть выкупает излишки только у станций до 15 кВт.
    feed_in = C.FEED_IN_KGS_PER_KWH["value"] if kwp <= C.FEED_IN_MAX_KWP else 0.0
    money = own * C.TARIFF_ELEC_KGS_PER_KWH["value"] + surplus * feed_in
    capex = kwp * C.CAPEX_KGS_PER_KWP["value"]
    payback = round(capex / money, 1) if money > 0 else None

    unver = C.unverified()
    return {
        "kwp": round(kwp, 1),
        "annual_kwh": round(kwh),
        "self_kwh": round(own),
        "surplus_kwh": round(surplus),
        "annual_kgs": round(money),
        "capex_kgs": round(capex),
        "payback_years": payback,
        "needs_measurement": len(unver) > 0,
        "unverified_inputs": [u["name"] for u in unver],
    }


def score_building(p_flat, area_m2, shading):
    s, parts = suitability(p_flat, area_m2, shading)
    return {
        "score": s,
        "score_parts": parts,
        "why": why(p_flat, area_m2, shading),
        "suitable": s >= C.SUITABLE_SCORE and area_m2 >= C.MIN_AREA_M2,
        **savings(area_m2, shading),
    }
