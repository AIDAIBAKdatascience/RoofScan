"""Геометрия без тяжёлых зависимостей: площадь, центр, плотность застройки."""
import math

R_EARTH = 6371000.0


def to_meters(lon, lat, lon0, lat0):
    """Локальная плоская проекция вокруг (lon0, lat0). Для города точности хватает."""
    x = math.radians(lon - lon0) * R_EARTH * math.cos(math.radians(lat0))
    y = math.radians(lat - lat0) * R_EARTH
    return x, y


def polygon_area_m2(ring):
    """Площадь кольца [[lon,lat],...] в м2 по формуле шнурков."""
    if len(ring) < 3:
        return 0.0
    lon0 = sum(p[0] for p in ring) / len(ring)
    lat0 = sum(p[1] for p in ring) / len(ring)
    pts = [to_meters(p[0], p[1], lon0, lat0) for p in ring]
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def centroid(ring):
    lon = sum(p[0] for p in ring) / len(ring)
    lat = sum(p[1] for p in ring) / len(ring)
    return lon, lat


def perimeter_m(ring):
    lon0, lat0 = centroid(ring)
    pts = [to_meters(p[0], p[1], lon0, lat0) for p in ring]
    per = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        per += math.hypot(x2 - x1, y2 - y1)
    return per


def compactness(ring):
    """4*pi*S/P^2. Круг = 1, квадрат ~0.785, изрезанный контур -> 0."""
    p = perimeter_m(ring)
    if p <= 0:
        return 0.0
    return min(1.0, 4 * math.pi * polygon_area_m2(ring) / (p * p))


def rect_fill(ring):
    """Какую долю описанного прямоугольника занимает контур. Прямоугольная крыша -> ~1."""
    lon0, lat0 = centroid(ring)
    pts = [to_meters(p[0], p[1], lon0, lat0) for p in ring]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    box = (max(xs) - min(xs)) * (max(ys) - min(ys))
    if box <= 0:
        return 0.0
    return min(1.0, polygon_area_m2(ring) / box)


def haversine_m(lon1, lat1, lon2, lat2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH * math.asin(math.sqrt(a))


def built_density(buildings, radius_m=300.0):
    """
    Прокси городского острова тепла: доля площади в радиусе radius_m,
    занятая зданиями. Считается из тех же данных OSM, ничего не выдумываем.
    Заменить на Landsat LST, когда появится растр.
    """
    circle = math.pi * radius_m ** 2
    if not buildings:
        return []
    # Сетка: сравниваем здание только с соседними клетками, а не со всем городом.
    # Иначе на реальной выгрузке OSM сборка базы идёт минутами вместо секунд.
    lat_max = max(abs(b["lat"]) for b in buildings)
    dlat = radius_m / 111000.0
    dlon = radius_m / (111000.0 * math.cos(math.radians(lat_max)))
    cells = {}
    for b in buildings:
        key = (int(b["lon"] // dlon), int(b["lat"] // dlat))
        cells.setdefault(key, []).append(b)
    out = []
    for b in buildings:
        cx, cy = int(b["lon"] // dlon), int(b["lat"] // dlat)
        s = 0.0
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                for o in cells.get((i, j), ()):
                    if haversine_m(b["lon"], b["lat"], o["lon"], o["lat"]) <= radius_m:
                        s += o["area_m2"]
        out.append(min(1.0, s / circle))
    return out
