from __future__ import annotations

from pathlib import Path
from typing import Optional

import matplotlib
import matplotlib.pyplot as plt

from skylang.interpreter import SimulationResult


class FlightVisualizer:
    """Matplotlib alapú kétpaneles 3D repülési pálya és telemetria vizualizáló."""

    def render(
        self,
        result: SimulationResult,
        title: str = "SkyLang 3D Repülési Szimuláció",
        save_path: Optional[str | Path] = None,
        show: bool = True,
    ) -> None:
        """Kétpaneles (3D pálya + telemetria profil) ábra generálása és mentése/megjelenítése."""
        if not show:
            matplotlib.use("Agg", force=True)

        pts = result.telemetry
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        zs = [p.z for p in pts]
        ts = [p.time_s for p in pts]
        batts = [p.battery for p in pts]

        fig = plt.figure(figsize=(14, 6))
        fig.suptitle(title, fontsize=13, fontweight="bold")

        # --- Bal panel: 3D repülési pálya ---
        ax3d = fig.add_subplot(1, 2, 1, projection="3d")
        ax3d.plot(xs, ys, zs, color="#1f77b4", linewidth=2.0, label="Repülési pálya")

        # Szaggatott drótvázas geofence téglatest
        hw = result.geofence.width / 2.0
        hh = result.geofence.height / 2.0
        ma = result.geofence.max_alt
        self._draw_geofence_box(ax3d, hw, hh, ma)

        # Eseménypontok jelölése
        takeoff_pts = [p for p in pts if p.event_type == "takeoff"]
        photo_pts = [p for p in pts if p.event_type == "photo"]
        wp_pts = [p for p in pts if p.event_type == "waypoint"]
        land_pts = [p for p in pts if p.event_type == "land"]

        if takeoff_pts:
            ax3d.scatter(
                [p.x for p in takeoff_pts],
                [p.y for p in takeoff_pts],
                [p.z for p in takeoff_pts],
                color="green",
                marker="^",
                s=90,
                zorder=5,
                label="Felszállás (takeoff)",
            )

        if wp_pts:
            ax3d.scatter(
                [p.x for p in wp_pts],
                [p.y for p in wp_pts],
                [p.z for p in wp_pts],
                color="#ff7f0e",
                marker="D",
                s=55,
                zorder=5,
                label="Waypoint",
            )

        if photo_pts:
            ax3d.scatter(
                [p.x for p in photo_pts],
                [p.y for p in photo_pts],
                [p.z for p in photo_pts],
                color="blue",
                marker="*",
                s=110,
                zorder=6,
                label="Fotó (photo)",
            )
            for p in photo_pts:
                if p.label:
                    ax3d.text(p.x, p.y, p.z + 2.0, p.label, fontsize=7, color="navy")

        if land_pts:
            ax3d.scatter(
                [p.x for p in land_pts],
                [p.y for p in land_pts],
                [p.z for p in land_pts],
                color="red",
                marker="s",
                s=85,
                zorder=5,
                label="Leszállás (land)",
            )

        ax3d.set_xlabel("Kelet X [m]")
        ax3d.set_ylabel("Észak Y [m]")
        ax3d.set_zlabel("Magasság Z [m]")
        ax3d.set_title("3D Repülési Pálya és Geofence")
        ax3d.legend(loc="upper left", fontsize=8)

        # --- Jobb panel: Telemetria profil (Akkumulátor % és Magasság m) ---
        ax_batt = fig.add_subplot(1, 2, 2)
        line_batt = ax_batt.plot(
            ts, batts, color="#2ca02c", linewidth=2.0, label="Akkumulátor (%)"
        )
        ax_batt.set_xlabel("Idő [s]")
        ax_batt.set_ylabel("Akkumulátor [%]", color="#2ca02c")
        ax_batt.tick_params(axis="y", labelcolor="#2ca02c")
        ax_batt.set_ylim(0, 105)
        ax_batt.grid(True, linestyle="--", alpha=0.5)

        ax_alt = ax_batt.twinx()
        line_alt = ax_alt.plot(
            ts, zs, color="#d62728", linewidth=2.0, linestyle="-.", label="Magasság (m)"
        )
        ax_alt.set_ylabel("Magasság [m]", color="#d62728")
        ax_alt.tick_params(axis="y", labelcolor="#d62728")
        ax_alt.set_ylim(0, max(ma * 1.1, max(zs, default=10.0) * 1.15))

        lines = line_batt + line_alt
        labels = [l.get_label() for l in lines]
        ax_batt.legend(lines, labels, loc="lower left", fontsize=9)
        ax_batt.set_title("Telemetria Profil (Akkumulátor és Magasság)")

        fig.tight_layout()

        if save_path is not None:
            out = Path(save_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(out, dpi=150)

        if show:
            plt.show()
        else:
            plt.close(fig)

    @staticmethod
    def _draw_geofence_box(ax3d: object, hw: float, hh: float, max_alt: float) -> None:
        """Szaggatott drótvázas geofence téglatest kirajzolása."""
        xs = [-hw, hw, hw, -hw, -hw]
        ys = [-hh, -hh, hh, hh, -hh]
        ax3d.plot(xs, ys, [0.0] * 5, color="gray", linestyle="--", linewidth=0.9, label="Geofence")
        ax3d.plot(xs, ys, [max_alt] * 5, color="gray", linestyle="--", linewidth=0.9)
        for cx, cy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
            ax3d.plot([cx, cx], [cy, cy], [0.0, max_alt], color="gray", linestyle="--", linewidth=0.9)
