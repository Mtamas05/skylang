from __future__ import annotations

import math
from pathlib import Path

from skylang.interpreter import SimulationResult


class WPLCompiler:
    """QGroundControl QGC WPL 110 (.waypoints) kódgenerátor WGS84 vetítéssel."""

    _EARTH_RADIUS_M = 6378137.0

    def to_wgs84(
        self, x_m: float, y_m: float, home_lat: float, home_lon: float
    ) -> tuple[float, float]:
        """Helyi ENU (méter) koordináták átalakítása WGS84 (lat, lon) fokokká."""
        d_lat = (y_m / self._EARTH_RADIUS_M) * (180.0 / math.pi)
        cos_lat = math.cos(math.radians(home_lat))
        if abs(cos_lat) < 1e-9:
            cos_lat = 1e-9
        d_lon = (x_m / (self._EARTH_RADIUS_M * cos_lat)) * (180.0 / math.pi)
        return home_lat + d_lat, home_lon + d_lon

    def compile(self, result: SimulationResult) -> str:
        """A szimulált telemetriai eseményekből QGC WPL 110 szöveget generál."""
        home = result.home
        lines: list[str] = ["QGC WPL 110"]

        def _row(
            idx: int,
            current: int,
            frame: int,
            cmd: int,
            p1: float,
            p2: float,
            p3: float,
            p4: float,
            lat: float,
            lon: float,
            alt: float,
            autocontinue: int = 1,
        ) -> str:
            return (
                f"{idx}\t{current}\t{frame}\t{cmd}\t"
                f"{p1:.6f}\t{p2:.6f}\t{p3:.6f}\t{p4:.6f}\t"
                f"{lat:.7f}\t{lon:.7f}\t{alt:.3f}\t{autocontinue}"
            )

        # 0. sor: Home pozíció (MAVLink 16, current=1, frame=0)
        lines.append(
            _row(
                idx=0,
                current=1,
                frame=0,
                cmd=16,
                p1=0.0,
                p2=0.0,
                p3=0.0,
                p4=0.0,
                lat=home.lat,
                lon=home.lon,
                alt=home.alt,
            )
        )

        idx = 1
        for pt in result.telemetry:
            lat, lon = self.to_wgs84(pt.x, pt.y, home.lat, home.lon)
            if pt.event_type == "takeoff":
                lines.append(
                    _row(idx, 0, 3, 22, 0.0, 0.0, 0.0, 0.0, lat, lon, pt.z)
                )
                idx += 1
            elif pt.event_type in ("move", "waypoint"):
                lines.append(
                    _row(idx, 0, 3, 16, 0.0, 0.0, 0.0, pt.yaw, lat, lon, pt.z)
                )
                idx += 1
            elif pt.event_type == "hover":
                lines.append(
                    _row(idx, 0, 3, 19, pt.duration_s, 0.0, 0.0, 0.0, lat, lon, pt.z)
                )
                idx += 1
            elif pt.event_type == "photo":
                lines.append(
                    _row(idx, 0, 3, 2000, 0.0, 0.0, 1.0, 0.0, lat, lon, pt.z)
                )
                idx += 1
            elif pt.event_type == "rth":
                lines.append(
                    _row(idx, 0, 3, 20, 0.0, 0.0, 0.0, 0.0, home.lat, home.lon, pt.z)
                )
                idx += 1
            elif pt.event_type == "land":
                lines.append(
                    _row(idx, 0, 3, 21, 0.0, 0.0, 0.0, 0.0, lat, lon, 0.0)
                )
                idx += 1

        return "\n".join(lines) + "\n"

    def write(self, result: SimulationResult, path: str | Path) -> int:
        """Kiírja a .waypoints fájlt és visszaadja a generált sorok számát."""
        content = self.compile(result)
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content, encoding="utf-8")
        return len(content.splitlines())
