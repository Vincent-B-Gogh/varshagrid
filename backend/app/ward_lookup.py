from dataclasses import dataclass
import json
from pathlib import Path


@dataclass(frozen=True)
class WardPolygon:
    jurisdiction: str
    ward_name: str
    bbox: tuple[float, float, float, float]  # (min_lon, min_lat, max_lon, max_lat)
    geometry_type: str
    coordinates: list


def _ring_contains(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) + 1e-15) + xi
        ):
            inside = not inside
        j = i
    return inside


def _polygon_contains(lon: float, lat: float, rings: list) -> bool:
    if not rings or not _ring_contains(lon, lat, rings[0]):
        return False
    for hole in rings[1:]:
        if _ring_contains(lon, lat, hole):
            return False
    return True


def _geometry_bbox(geom_type: str, coords: list) -> tuple[float, float, float, float]:
    min_lon = float("inf")
    max_lon = float("-inf")
    min_lat = float("inf")
    max_lat = float("-inf")

    polys = [coords] if geom_type == "Polygon" else coords
    for poly in polys:
        if not poly:
            continue
        for pt in poly[0]:
            lon, lat = pt[0], pt[1]
            if lon < min_lon:
                min_lon = lon
            if lon > max_lon:
                max_lon = lon
            if lat < min_lat:
                min_lat = lat
            if lat > max_lat:
                max_lat = lat
    return (min_lon, min_lat, max_lon, max_lat)


class WardResolver:
    def __init__(self, pmc_path: Path, pcmc_path: Path) -> None:
        self._wards: list[WardPolygon] = []
        self.pmc_count = self._load_file(pmc_path, "PMC")
        self.pcmc_count = self._load_file(pcmc_path, "PCMC")

    def _load_file(self, path: Path, jurisdiction: str) -> int:
        if not path.exists():
            return 0
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        features = data.get("features", [])
        loaded = 0
        for idx, feat in enumerate(features):
            geom = feat.get("geometry") or {}
            geom_type = geom.get("type")
            coords = geom.get("coordinates")
            if geom_type not in ("Polygon", "MultiPolygon") or not coords:
                continue
            props = feat.get("properties") or {}
            ward_name = str(props.get("name") or f"{jurisdiction} Ward {idx + 1}").strip()
            bbox = _geometry_bbox(geom_type, coords)
            self._wards.append(
                WardPolygon(
                    jurisdiction=jurisdiction,
                    ward_name=ward_name,
                    bbox=bbox,
                    geometry_type=geom_type,
                    coordinates=coords,
                )
            )
            loaded += 1
        return loaded

    def resolve(self, latitude: float, longitude: float) -> tuple[str, str | None]:
        for ward in self._wards:
            min_lon, min_lat, max_lon, max_lat = ward.bbox
            if not (min_lon <= longitude <= max_lon and min_lat <= latitude <= max_lat):
                continue
            if ward.geometry_type == "Polygon":
                if _polygon_contains(longitude, latitude, ward.coordinates):
                    return ward.jurisdiction, ward.ward_name
            elif ward.geometry_type == "MultiPolygon":
                if any(_polygon_contains(longitude, latitude, poly) for poly in ward.coordinates):
                    return ward.jurisdiction, ward.ward_name
        return "OUTSIDE_WARD", None
