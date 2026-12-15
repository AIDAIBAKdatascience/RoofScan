"""Предсказание «плоская крыша» для здания. Если модели нет — честное правило."""
import os, pickle, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from features import extract

_CACHE = {}


def load(path=None):
    path = path or os.path.join(HERE, "roof_model.pkl")
    if path not in _CACHE:
        _CACHE[path] = pickle.load(open(path, "rb")) if os.path.exists(path) else None
    return _CACHE[path]


def rule_based(human):
    """
    Запасной вариант без модели: большая компактная постройка с 3+ этажами
    почти всегда имеет плоскую кровлю, маленький частный дом — скатную.
    Это baseline, а не ML. В интерфейсе так и подписано.
    """
    p = 0.5
    if human["area_m2"] > 500: p += 0.25
    if human["area_m2"] < 200: p -= 0.25
    if human["rect_fill"] > 0.9: p += 0.10
    if human["levels"] >= 3: p += 0.15
    if human["kind"] == "house": p -= 0.35
    if human["kind"] in ("commercial", "retail", "industrial", "warehouse", "office"): p += 0.10
    return max(0.02, min(0.98, p))


def predict(feature, model_path=None):
    """-> (p_flat, source, human_features)"""
    vec, human = extract(feature)
    m = load(model_path)
    if m is None:
        return rule_based(human), "rule", human
    p = float(m["clf"].predict_proba([vec])[0][1])
    return p, "model", human
