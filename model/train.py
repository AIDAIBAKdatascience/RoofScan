"""
Обучает классификатор «плоская / скатная крыша» по геометрии контура и тегам OSM.

Метки берутся из тега roof:shape — это бесплатная разметка, которая уже есть в OSM.
Своей ручной разметкой (200 крыш по снимкам) этот набор дополняется в среду.

    python model/train.py --input data/demo_buildings.geojson

Кладёт model/roof_model.pkl и model/metrics.json
"""
import argparse, json, os, sys, pickle

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import numpy as np
from features import extract, label_from_tag, FEATURE_NAMES


def load_xy(path):
    gj = json.load(open(path, encoding="utf-8"))
    X, y, ids = [], [], []
    for f in gj["features"]:
        lab = label_from_tag(f)
        if lab is None:
            continue
        vec, _ = extract(f)
        X.append(vec); y.append(lab); ids.append(f.get("id"))
    return np.array(X, float), np.array(y, int), ids


def metrics(y_true, y_pred):
    tp = int(((y_pred == 1) & (y_true == 1)).sum())
    tn = int(((y_pred == 0) & (y_true == 0)).sum())
    fp = int(((y_pred == 1) & (y_true == 0)).sum())
    fn = int(((y_pred == 0) & (y_true == 1)).sum())
    acc = (tp + tn) / max(1, len(y_true))
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    return {"accuracy": round(acc, 3), "precision": round(prec, 3),
            "recall": round(rec, 3), "f1": round(f1, 3),
            "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
            "n": int(len(y_true))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/demo_buildings.geojson")
    ap.add_argument("--test-size", type=float, default=0.3)
    a = ap.parse_args()

    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.model_selection import train_test_split

    X, y, _ = load_xy(a.input)
    if len(y) < 30:
        sys.exit(f"Слишком мало размеченных зданий: {len(y)}. Нужна ручная разметка.")

    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=a.test_size,
                                          random_state=0, stratify=y)
    clf = GradientBoostingClassifier(random_state=0)
    clf.fit(Xtr, ytr)

    model_m = metrics(yte, clf.predict(Xte))

    # Baseline: все крыши того типа, которого больше в обучении. Если модель его не обгоняет — она бесполезна.
    major = int(round(ytr.mean()))
    base_m = metrics(yte, np.full_like(yte, major))

    out = {
        "model": "GradientBoostingClassifier на геометрии контура и тегах OSM",
        "features": FEATURE_NAMES,
        "train_size": int(len(ytr)),
        "test_size": int(len(yte)),
        "model_metrics": model_m,
        "baseline": {"rule": "все крыши считаем " + ("плоскими" if major else "скатными"), **base_m},
        "f1_gain_over_baseline": round(model_m["f1"] - base_m["f1"], 3),
        "data_source": a.input,
        "labels_from": "тег roof:shape в OSM",
        "caveat": "Метрики на этом наборе. При смене данных перезапустить train.py.",
    }
    json.dump(out, open(os.path.join(HERE, "metrics.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    pickle.dump({"clf": clf, "features": FEATURE_NAMES},
                open(os.path.join(HERE, "roof_model.pkl"), "wb"))

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
