#!/usr/bin/env python3
"""Export the dataset the manuscript is computed from.

The raw OMNeT++ scalar files are 5.4 GB, which is not a useful thing to hand a
reader. What a reader needs in order to check or reuse the results is the
per-run metrics behind every table and figure, on the denominators the paper
defines, plus the two breakdowns the mechanism section rests on. Those are a
few megabytes and they regenerate every reported number.

Usage: make_dataset.py <results_root> <out_dir>
"""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import campaign as C

CAMPAIGNS = {
    "main": "v2_main",
    "field": "v2_field",
    "cap5": "v2_cap5",
    "cap20": "v2_cap20",
}
import run_detail as D

METRICS = ["satisfaction", "cache_service", "valid_cache_service",
           "stale_delivery", "stale_cache_hits", "latency_ms", "energy_J"]

SCENARIO = {"main": "single-sink field", "cap5": "single-sink field",
            "cap20": "single-sink field", "field": "distributed field"}

# Columns appended to the twelve the earlier release carried. Each is either a
# quantity the reduction already computed and did not export, or a parameter
# read back out of the run's own scalar file. Nothing here is inferred from a
# configuration name: the capacity grid, for one, reuses the same names at
# three different Content Store sizes, so the name does not identify the run.
EXTRA = ["scenario", "hops", "fresh_delivery", "producer_service",
         "nodes", "energy_per_node_J",
         "cs_max_entries", "age_transparent", "age_mode",
         "residual_header_bytes", "at_nodes",
         "replacement_policy", "placement_policy", "selector",
         "expert_pool", "fixed_expert",
         "declared_lifetimes_s", "validity_scale", "version_interval_s",
         "cs_module", "processor_module"]

PARAM_COL = {
    "cs_max_entries": "ndn_cs_maxEntries",
    "age_transparent": "ndn_cs_ageTransparent",
    "age_mode": "ndn_cs_ageMode",
    "residual_header_bytes": "ndn_cs_residualHeaderBytes",
    "at_nodes": "at_nodes",
    "replacement_policy": "ndn_cs_replacementPolicy",
    "placement_policy": "ndn_processor_placementPolicy",
    "selector": "ndn_processor_selector",
    "expert_pool": "ndn_processor_experts",
    "fixed_expert": "ndn_processor_fixedExpert",
    "declared_lifetimes_s": "producer_freshnessClasses",
    "validity_scale": "consumer_validityScale",
    "version_interval_s": "consumer_versionInterval",
    "cs_module": "ndn_cs_typename",
    "processor_module": "ndn_processor_typename",
    "nodes": "nodes",
    "energy_per_node_J": "energy_per_node_J",
}

REGIME_COLS = ["issued", "satisfied", "satisfaction", "cache_service",
               "valid_cache_service", "producer_service", "fresh_delivery",
               "stale_delivery", "latency_ms", "hops"]


def _strip_unit(v):
    """8B -> 8, 30s -> 30; anything else is passed through unchanged."""
    import re as _re
    m = _re.match(r"^(-?\d+(?:\.\d+)?)[a-zA-Z]+$", (v or "").strip())
    return m.group(1) if m else (v or "")


def configs_in(d):
    out = set()
    for p in d.glob("*.sca"):
        m = re.match(r"(.+)-\d+\.sca$", p.name)
        if m:
            out.add(m.group(1))
    return sorted(out)


def main(root, outdir):
    root, outdir = Path(root), Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    # 1. per-run metrics: the table every number in the paper is reduced from.
    #    The first twelve columns are the reduction in campaign.py, unchanged,
    #    so that a reader who used the earlier file keeps the same values. The
    #    rest describe the run well enough to analyse the file on its own.
    rows = 0
    regime_rows = 0
    rf = open(outdir / "per_run_by_regime.csv", "w", newline="")
    rw = csv.writer(rf)
    rw.writerow(["campaign", "config", "seed", "regime", "regime_name"] + REGIME_COLS)

    with open(outdir / "per_run_metrics.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["campaign", "config", "seed"] + METRICS
                   + ["satisfied", "issued"] + EXTRA)
        for camp, sub in CAMPAIGNS.items():
            d = root / sub
            if not d.is_dir():
                print(f"  {sub}: not present, skipped")
                continue
            for cfg in configs_in(d):
                m = C.config_metrics(d, cfg)
                for seed in sorted(m, key=int):
                    v = m[seed]
                    path = d / f"{cfg}-{seed}.sca"
                    if not path.exists():
                        path = d / f"{cfg}-{seed}.sca.gz"
                    params, per, tot = D.read_run(path)

                    extra = []
                    for col in EXTRA:
                        if col == "scenario":
                            extra.append(SCENARIO.get(camp, ""))
                        elif col in ("hops", "fresh_delivery", "producer_service"):
                            t = D.rates(tot) or {}
                            extra.append(f"{t.get(col, float('nan')):.6g}")
                        else:
                            raw = params.get(PARAM_COL[col], "")
                            extra.append(_strip_unit(raw)
                                         if col in ("residual_header_bytes",
                                                    "version_interval_s")
                                         else raw)

                    w.writerow([camp, cfg, seed]
                               + [f"{v[k]:.6g}" for k in METRICS]
                               + [f"{v.get('satisfied', ''):.6g}" if v.get('satisfied') else "",
                                  f"{v.get('issued', ''):.6g}" if v.get('issued') else ""]
                               + extra)
                    rows += 1

                    for reg in sorted(per):
                        t = D.rates(per[reg])
                        if not t:
                            continue
                        rw.writerow([camp, cfg, seed, reg,
                                     D.REGIME_NAME.get(reg, "")]
                                    + [f"{t[k]:.6g}" for k in REGIME_COLS])
                        regime_rows += 1
    rf.close()
    print(f"per_run_metrics.csv: {rows} runs")
    print(f"per_run_by_regime.csv: {regime_rows} rows")

    # 2. staleness by hand-off count, which is the paper's central mechanism
    n = 0
    with open(outdir / "handoff_breakdown.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["config", "handoffs_M", "delivered", "stale_pct", "mean_age_over_F",
                    "note"])
        for cfg in ("Fixed-LCE-LRU", "AT-LCE-LRU", "ATD-LCE-LRU"):
            t, _ = C.restamp_table(root / "v2_main", cfg)
            top = max(t) if t else None
            for mm in sorted(t):
                note = "top bucket is M or more" if mm == top else ""
                w.writerow([cfg, mm, f"{t[mm][0]:.0f}", f"{t[mm][1]:.4f}",
                            f"{t[mm][2]:.4f}", note])
                n += 1
    print(f"handoff_breakdown.csv: {n} rows")

    # 3. staleness by hop distance and regime
    n = 0
    with open(outdir / "depth_breakdown.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["config", "regime", "hops", "delivered", "stale_pct"])
        for cfg in ("Fixed-LCE-LRU", "AT-LCE-LRU", "Fixed-LCD-LRU"):
            t = C.depth_table(root / "v2_main", cfg)
            if isinstance(t, tuple):
                t = t[0]
            for reg in sorted(t):
                for h in sorted(t[reg]):
                    pct, cnt = t[reg][h]
                    w.writerow([cfg, reg, h, f"{cnt:.0f}", f"{pct:.4f}"])
                    n += 1
    print(f"depth_breakdown.csv: {n} rows")

    # 4. a machine-readable description, so the files are self-explaining
    (outdir / "README.md").write_text('# Dataset: age-transparent freshness in NDN-based IoT networks\n\nEvery number, table and figure in the manuscript is reduced from these files.\nThey are exported by `analysis/make_dataset.py` from the raw OMNeT++ scalar\nfiles, which run to 5.4 GB and are available from the authors.\n\nFour campaigns are covered. `main` is the single-sink field at the default\nContent Store size, `cap5` and `cap20` repeat the twelve caching policies at\nContent Store sizes 5 and 20, and `field` is the second scenario, in which\nevery node publishes. The same configuration name appears in more than one\ncampaign at a different Content Store size, so the name alone does not identify\na run: read `campaign` and `cs_max_entries` as well.\n\n## per_run_metrics.csv\n\nOne row per simulation run, 1480 rows. `seed` is the RNG seed, and it also\nfixes the workload, so a configuration and its age-transparent counterpart at\nthe same seed see exactly the same Interests. That is what makes the paired\ntests in the paper legitimate.\n\nAll delivery-side rates share one denominator, the Data packets a consumer\nreceived. `satisfaction` is the exception and is per Interest issued.\nThe three compromised sensors (0, 5, 30) are excluded from every consumer-side\nrate: they request names that are never requested twice, so their traffic is\nnever served from a cache and never stale, and including it would dilute every\nrate in the pollution regime without saying anything about caching. Energy is\nsummed over all 36 nodes, because every node spends it.\n\n### Measured results\n\n| column | meaning |\n|---|---|\n| `satisfaction` | Interests satisfied, over Interests issued |\n| `cache_service` | share of deliveries answered by a Content Store |\n| `valid_cache_service` | share answered by a Content Store and still inside the publisher\'s lifetime |\n| `producer_service` | share answered by the publisher, that is `1 - cache_service` |\n| `fresh_delivery` | share delivered inside the publisher\'s lifetime, from anywhere |\n| `stale_delivery` | share delivered past the publisher\'s lifetime |\n| `stale_cache_hits` | `cache_service` minus `valid_cache_service` |\n| `latency_ms` | mean Interest-to-Data interval, over satisfied Interests |\n| `hops` | mean hop count of a delivery |\n| `energy_J` | field-wide radio energy drawn, 36 nodes on 50 J cells |\n| `energy_per_node_J` | `energy_J` divided by `nodes` |\n| `satisfied`, `issued` | the two counts the rates above are formed from |\n\n`stale_cache_hits` equals `stale_delivery` in every row of this release. That\nis not a duplicated column: the two are computed from different counters, and\ntheir agreement is the statement that no delivery is ever stale unless a\nContent Store answered it, which is what one expects when the publisher always\nanswers with a copy it has just made. A row where they disagree would mean a\nstale copy reached a consumer from somewhere other than a cache.\n\n### What the run was configured to do\n\nThese columns are read back out of each run\'s own scalar file, not out of the\nini. An ini assignment can be silently outranked by a NED assignment written\nwithout `default()`, so the record of what a run actually did is the record the\nrun itself wrote.\n\n| column | meaning |\n|---|---|\n| `scenario` | single-sink field, or the distributed field of the second scenario |\n| `cs_max_entries` | Content Store capacity in items |\n| `age_transparent` | whether a cached copy expires at the publisher\'s deadline |\n| `age_mode` | `origin` reads a producer timestamp, `decrement` carries the residual lifetime hop by hop |\n| `residual_header_bytes` | bytes charged to the frame for the link-local annotation |\n| `at_nodes` | how many of the 36 sensors run the rule |\n| `replacement_policy` | Content Store eviction rule |\n| `placement_policy` | admission rule at the forwarder |\n| `selector`, `expert_pool`, `fixed_expert` | the policy portfolio and the index held fixed in it |\n| `declared_lifetimes_s` | the lifetime classes the publisher declares |\n| `validity_scale` | factor by which the publisher under-declares the true lifetime |\n| `version_interval_s` | version interval for the versioned-naming comparison, 0 when off |\n| `cs_module`, `processor_module` | the modules that were instantiated |\n\nA value of `mixed` means the sensors of that run did not agree, which is the\ncase in the partial-deployment configurations, where the rule is on at half the\nfield. Reporting one of the two values there would be a false statement about\nthe run. An empty cell means the run\'s scalar file does not record that\nparameter, which happens when no module read it; it does not mean zero.\n\n## per_run_by_regime.csv\n\nThe same delivery-side metrics, split by operating regime, 5920 rows. The\nregimes are 0 stationary, 1 popularity drift, 2 cache pollution and 3 flash\ncrowd, and `regime_name` spells each one out. Summing a regime\'s counts back up\nreproduces the corresponding row of `per_run_metrics.csv`.\n\n## handoff_breakdown.csv\n\nDeliveries grouped by how many Content Stores answered with the copy before it\narrived. This is the paper\'s independent variable. The counter saturates, so\nthe highest bucket means "that many hand-offs or more" and is flagged in the\n`note` column.\n\n## depth_breakdown.csv\n\nDeliveries grouped by the consumer\'s hop distance from the publisher, measured\nfrom the forwarding state actually installed, and split by operating regime.\n\n## Reproducing\n\n`analysis/reproduce.sh <results_dir>` recomputes the dataset and the headline\nnumbers from the raw scalar files. These CSVs are that same reduction, exported\nfor readers who would rather not run the simulator.\n')
    print("README.md written")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
