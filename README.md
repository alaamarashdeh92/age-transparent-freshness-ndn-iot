# Age-Transparent Freshness in NDN-Based IoT Networks

Simulator, scenarios, analysis pipeline and dataset for the manuscript
*Age-Transparent Freshness: Bounding the Age of Cached Sensor Readings in
NDN-Based IoT Networks*, submitted to *Discover Computing* (Springer Nature).

Every number, table and figure in that manuscript is recomputed from recorded
simulation output by the pipeline in `analysis/`; none is typed by hand.

## The problem, in one paragraph

Named Data Networking measures the freshness of a cached object from the moment
that object **arrives at the node holding it**, which the packet format
specification states explicitly. Every Content Store that answers a request
therefore restarts the countdown, and the lifetime already spent upstream is
forgotten. For a sensing deployment this separates the lifetime the network
enforces from the validity the application depends on, and the error compounds
with the number of caches that handle a copy. This repository contains the
measurement of that effect and a rule that removes it: a node expires a cached
copy at the publisher's deadline rather than one lifetime after its own
arrival.

That rule is not new. Freshness-Driven Caching (Amadeo et al., *Sensors* 2020,
20(7), 1985) reaches the same expiry from a producer timestamp and clocks
synchronized to a satellite time source, and FDC is implemented here as a
baseline so that its two halves, a probabilistic admission rule and the expiry
rule, can be run apart and attributed. What this repository adds is a
realization of the expiry rule that a constrained sensing node can run: the
residual lifetime travels hop by hop as an ignorable link-local annotation, so
no two clocks are compared and nothing inside the signed portion of the Data
packet is modified.

## Layout

| path | contents |
|---|---|
| `src/` | the OMNeT++ model: NDN forwarder (PIT, FIB, Content Store), applications, policies |
| `simulations/` | scenario topologies and every configuration reported in the paper |
| `python/` | campaign orchestration, and the bridge for the learned comparators |
| `analysis/` | the analysis pipeline that turns recorded output into every number, table and figure |
| `data/` | the per-run dataset the manuscript is reduced from |
| `verification/` | the recorded audits: equation-to-code map, binary equivalence, reference checks |

`simulations/configs/omnetpp.ini` carries the fifty configurations the
manuscript reports, together with the four abstract sections they inherit from,
and nothing else. The configurations in `data/per_run_metrics.csv` and the
configurations in the ini are the same set.

The change the paper proposes lives in `src/ndn/tables/CS.{h,cc,ned}`. It is
small on purpose: `ageTransparent` selects it and `ageMode` chooses the
realization. `origin` reads the publisher's deadline from the packet's
generation time, which is FDC's route and needs a common time base.
`decrement` carries the residual lifetime in its own hop-by-hop annotation
(`hasResidual` and `residualFreshness` in `NdnPackets.msg`), modelling an
ignorable NDNLPv2 header field, and charges its eight bytes to the frame
through `residualHeaderBytes`. Eight is the real TLV size, not an estimate: a
type drawn from the ignorable block [800, 959] takes three octets under NDN's
VAR-NUMBER rule, the length takes one, and a millisecond value large enough for
the 300 s lifetime class takes four. The signed `FreshnessPeriod` is never
rewritten under either mode.

Two properties of the annotation are enforced in the code rather than only
argued for in the paper. It is link-local: a node that does not implement it
neither honors it nor relays it, which `NDNProcessor::processData` effects by
stripping the field. And an honored residual is clamped at the lifetime the
publisher signed, so a forged annotation can buy a copy at most one full
declared period at the next hop, which is what standard NDN already gives. The
Content Store records `annotationsAttached` and `annotationsCharged` so the
on-wire cost is counted rather than inferred.

The FDC baseline lives in `src/shade/ShadeNDNProcessor.cc`, as the `FDC`
admission rule, implementing Equations (2) to (4) of that paper with the
authors' threshold weight of 0.125. Select it with
`**.ndn.processor.experts = "FDC-LRU"`.

| configuration | what it is |
|---|---|
| `Fixed-LCE-LRU` | standard NDN, leave-copy-everywhere with LRU |
| `AT-LCE-LRU` | the expiry rule, timestamp realization |
| `ATD-LCE-LRU` | the expiry rule, clock-free realization |
| `Fixed-FDCA-LRU` | FDC's admission rule on the standard per-hop expiry |
| `AT-FDCA-LRU` | FDC as published, both halves |
| `ATD-FDCA-LRU` | FDC's admission rule on the clock-free expiry |
| `Ver30-LCE-LRU`, `Ver90-LCE-LRU` | versioned naming, 30 and 90 s version intervals |
| `Short2/3/4-LCE-LRU` | a publisher under-declaring the lifetime by 2, 3 and 4 |
| `Half-AT-LCE-LRU`, `Half-ATD-LCE-LRU` | the rule at half the field |
| `C5/C20/C40-*` | the Content Store capacity sweep |
| `Field-*` | the second scenario, every node publishing |

## Requirements

OMNeT++ 6.4 and INET 4.6, built and reachable as `../inet4.6` beside this
directory, or wherever `INET_PROJ` points. The ZeroMQ development package
(`libzmq3-dev` on Debian and Ubuntu) is needed at link time, because the bridge
to the learned comparators is compiled in whether or not it is used. The
learned comparators themselves additionally need PyTorch and pyzmq at run time;
every other configuration runs without them.

Nothing else is required. Earlier versions of this model also linked Simu5G,
for a cellular gateway node that none of the scenarios reported here
instantiate; that node and the dependency on it have been removed.

## Reproducing the paper

```bash
# build
make makefiles && make MODE=release -j$(nproc)

# one configuration, one seed; the launcher runs from simulations/configs,
# so the ini is named relative to that directory
simulations/run -c Fixed-LCE-LRU -r 10 -f omnetpp.ini --result-dir=results/main

# a campaign: every configuration x seed pair, in parallel, resumable
cd python && python3 -m shade.run_matrix \
    --configs Fixed-LCE-LRU AT-LCE-LRU --seeds 10-29 --out ../results/main --jobs 10

# recompute the dataset and the headline numbers from a campaign; the export
# lands in dataset/ beside the results, so a partial run cannot overwrite the
# released data/ by accident
analysis/reproduce.sh <results_dir>

# to refresh the released dataset itself, from a complete campaign
analysis/reproduce.sh <results_dir> ../data
```

A full campaign is 1480 runs. One run of the 36-node field takes a few minutes
at the reported simulation time limit, so the campaign is hours of wall clock
on a workstation, not minutes.

`analysis/verify_refs.py` checks every bibliography entry against Crossref,
Semantic Scholar and OpenAlex on title, year, first author, author count and
page range; `verification/references.md` is the recorded result, including the
one page range the check found wrong and the four flags it resolved.

`analysis/reproduce.sh` also runs the checks the manuscript depends on: that no ini
assignment was silently ignored, that no result file is a truncated stub, that
no quantity the pipeline computes is left unreported, and that the rendered PDF
contains no placeholder.

## Dataset

`data/` holds the reduction behind every reported number. The raw OMNeT++
scalar files are 5.4 GB, which is not a useful thing to hand a reader; these
few megabytes regenerate every number, table and figure.

| file | rows | contents |
|---|---|---|
| `per_run_metrics.csv` | 1480 | one row per run: the delivery-side rates, latency, hop count and energy, and the parameter values the run actually used |
| `per_run_by_regime.csv` | 5920 | the same rates split by operating regime, which sum back to the per-run row |
| `handoff_breakdown.csv` | 24 | deliveries grouped by how many Content Stores answered with the copy before it arrived |
| `depth_breakdown.csv` | 108 | deliveries grouped by the consumer's hop distance from the publisher |

The per-run file carries the configuration alongside the result, so it can be
analysed without reading the ini: Content Store capacity, whether the rule was
on and in which realization, how many of the 36 nodes ran it, the admission and
replacement rules, the declared lifetimes and any under-declaration. Those
columns are read back out of each run's own scalar file rather than out of the
ini, because a NED assignment written without `default()` silently outranks an
ini line, and the record of what a run did is the record the run itself wrote.
The capacity grid is the reason this matters in practice: it reuses the same
configuration names at three different Content Store sizes, so a name on its
own does not identify a run.

`data/README.md` carries the full schema, the denominator conventions and what
an empty cell means.

## License

MIT for the code in this repository. OMNeT++ and INET carry their own licenses.
