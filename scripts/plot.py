"""Regenerate the README figure from an experiment output directory."""
import argparse
from pathlib import Path
import json
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

parser = argparse.ArgumentParser()
parser.add_argument("--results", type=Path, default=Path("examples/seed42"))
args = parser.parse_args()
root = args.results
plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none", "axes.spines.top": False,
                     "axes.spines.right": False, "figure.facecolor": "#fafafa", "axes.facecolor": "#fafafa"})
data = pd.read_csv(root / "rankings.csv")
report = json.loads((root / "summary.json").read_text())
top = data.head(10).iloc[::-1]
fig, axes = plt.subplots(1, 2, figsize=(11, 5))
axes[0].barh(top.site_id, top.score, color="#357eae")
axes[0].set_xlabel("Weighted utility (higher is better)")
axes[0].set_title("Top ten fictional candidates")
axes[1].scatter(data.longitude, data.latitude, c=data.score, cmap="Blues", s=14, alpha=.35)
lookup = data.set_index("site_id")
ids = report["optimized_route"][1:-1]
coords = [(30.2672, -97.7431)] + [(lookup.loc[i, "latitude"], lookup.loc[i, "longitude"]) for i in ids] + [(30.2672, -97.7431)]
axes[1].plot([c[1] for c in coords], [c[0] for c in coords], "o-", color="#d36536", linewidth=1.5)
for n, (lat, lon) in enumerate(coords[:-1]):
    axes[1].annotate("Home" if n == 0 else str(n), (lon, lat), xytext=(4, 4), textcoords="offset points", fontsize=9)
axes[1].set_xlabel("Longitude (degrees)")
axes[1].set_ylabel("Latitude (degrees)")
axes[1].set_title("Optimized tour · schematic geographic coordinates")
TITLE = "Site ranking & visit routing · synthetic candidates"

fig.suptitle(TITLE, fontsize=15, fontweight="bold")
fig.text(.5, .01, "Synthetic demonstration · seed 42 by default · conditional on model assumptions", ha="center", fontsize=9, color="#555")
fig.tight_layout(rect=[0, .05, 1, .93])
fig.savefig(root / "overview.svg", bbox_inches="tight", metadata={"Date": None})
