#!/usr/bin/env python3
"""Per-run detail that the headline reduction in campaign.py does not carry.

Two kinds of thing are read here, and both come out of the run's own scalar
file rather than out of the ini:

  1. The parameter values the run actually used. An ini assignment can be
     silently outranked by a NED assignment written without default(), so the
     only trustworthy record of what a run did is what the run itself wrote
     down. The `par` lines are that record.

  2. The delivery-side metrics split by operating regime, on the same
     denominator and the same consumer set the paper uses.

A parameter that differs across the sensors of one run is reported as "mixed"
rather than as one of its values. Partial deployment is exactly that case: the
rule is on at half the field, so a single value would be a false statement
about the run.
"""
import collections
import gzip
import re

# Same exclusions as campaign.run_metrics: the three compromised sensors ask
# for names that are never requested twice, so their traffic is never served
# from a cache and never stale, and including it dilutes every rate.
ATTACKERS = {0, 5, 30}
CONS_KEYS = ("issued", "satisfied", "fromCache", "freshFromCache",
             "stale", "fresh", "latencySum", "hopSum")
REGIME_NAME = {0: "stationary", 1: "popularity drift", 2: "cache pollution",
               3: "flash crowd"}

# module suffix -> parameters wanted from it
WANTED = {
    ".ndn.cs": ("maxEntries", "ageTransparent", "ageMode", "residualHeaderBytes",
                "replacementPolicy", "typename"),
    ".ndn.processor": ("experts", "fixedExpert", "selector", "placementPolicy",
                       "typename"),
    ".consumer": ("versionInterval", "validityScale"),
    ".producer": ("freshnessPeriod", "freshnessClasses"),
}
_SENSOR = re.compile(r"sensor\[(\d+)\]")


def _unquote(v):
    v = v.strip()
    if v.startswith('"') and v.endswith('"'):
        v = v[1:-1]
    return v.replace('\\"', '"').strip('"')


def _num(v):
    """A plain number out of an OMNeT++ value, units dropped."""
    m = re.match(r"^(-?\d+(?:\.\d+)?)(?:[a-zA-Z]+)?$", v.strip())
    return m.group(1) if m else None


def read_run(path):
    """-> (params, per_regime, totals) for one .sca file."""
    op = gzip.open if str(path).endswith(".gz") else open
    seen = collections.defaultdict(set)      # (suffix, param) -> {values}
    at_nodes = set()
    per = collections.defaultdict(lambda: collections.defaultdict(float))
    tot = collections.defaultdict(float)
    residual, cells = 0.0, 0
    with op(path, "rt", errors="replace") as fh:
        for line in fh:
            if line.startswith("par "):
                parts = line.split(None, 3)
                if len(parts) < 4:
                    continue
                _, mod, pname, val = parts
                s = _SENSOR.search(mod)
                if not s:
                    continue
                for suf, names in WANTED.items():
                    if mod.endswith(suf) and pname in names:
                        v = _unquote(val)
                        seen[(suf, pname)].add(v)
                        if suf == ".ndn.cs" and pname == "ageTransparent" and v == "true":
                            at_nodes.add(int(s.group(1)))
            elif line.startswith("scalar "):
                parts = line.split(None, 3)
                if len(parts) < 4:
                    continue
                _, mod, name, val = parts
                if name == "residualEnergyCapacity:last":
                    try:
                        residual += float(val); cells += 1
                    except ValueError:
                        pass
                    continue
                if not mod.endswith(".consumer"):
                    continue
                s = _SENSOR.search(mod)
                if s and int(s.group(1)) in ATTACKERS:
                    continue
                m = re.match(r"R(\d+):(\w+)$", name)
                if not m or m.group(2) not in CONS_KEYS:
                    continue
                try:
                    x = float(val)
                except ValueError:
                    continue
                per[int(m.group(1))][m.group(2)] += x
                tot[m.group(2)] += x

    params = {}
    for (suf, pname), vals in seen.items():
        key = suf.strip(".").replace(".", "_") + "_" + pname
        params[key] = next(iter(vals)) if len(vals) == 1 else "mixed"
    params["at_nodes"] = str(len(at_nodes))
    # Every node starts on a 50 J cell, so the field-wide draw is what the
    # cells no longer hold.
    params["nodes"] = str(cells)
    params["energy_J"] = f"{50.0 * cells - residual:.6g}" if cells else ""
    params["energy_per_node_J"] = (f"{(50.0 * cells - residual) / cells:.6g}"
                                   if cells else "")
    return params, per, tot


def rates(c):
    """Delivery-side rates on the paper's denominator, or None if nothing ran."""
    iss, sat = c.get("issued", 0.0), c.get("satisfied", 0.0)
    if sat <= 0:
        return None
    return {
        "issued": iss,
        "satisfied": sat,
        "satisfaction": sat / iss if iss else float("nan"),
        "cache_service": c.get("fromCache", 0.0) / sat,
        "valid_cache_service": c.get("freshFromCache", 0.0) / sat,
        "producer_service": 1.0 - c.get("fromCache", 0.0) / sat,
        "fresh_delivery": c.get("fresh", 0.0) / sat,
        "stale_delivery": c.get("stale", 0.0) / sat,
        "latency_ms": 1000 * c.get("latencySum", 0.0) / sat,
        "hops": c.get("hopSum", 0.0) / sat,
    }
