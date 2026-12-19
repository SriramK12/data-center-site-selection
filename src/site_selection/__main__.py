import argparse
import json
from pathlib import Path
import pandas as pd
from .model import analyze, demo_sites


def main():
    parser = argparse.ArgumentParser(description="Rank sites and optimize a visit tour")
    parser.add_argument("--sites", type=Path, help="CSV; omit for 150 synthetic candidates")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--simulations", type=int, default=1000)
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    frame = pd.read_csv(args.sites, dtype={"site_id": str}) if args.sites else demo_sites(args.seed)
    ranked, scenarios, report = analyze(frame, args.seed, args.simulations)
    report["site_data_source"] = str(args.sites) if args.sites else "synthetic demonstration"
    args.output.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.output / "input_sites.csv", index=False)
    ranked.to_csv(args.output / "rankings.csv", index=False)
    scenarios.to_csv(args.output / "travel_scenarios.csv", index=False)
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
