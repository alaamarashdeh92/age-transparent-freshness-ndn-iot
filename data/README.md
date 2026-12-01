# Dataset: age-transparent freshness in NDN-based IoT networks

Every number, table and figure in the manuscript is reduced from these files.
They are exported by `analysis/make_dataset.py` from the raw OMNeT++ scalar
files, which run to 5.4 GB and are available from the authors.

Four campaigns are covered. `main` is the single-sink field at the default
Content Store size, `cap5` and `cap20` repeat the twelve caching policies at
Content Store sizes 5 and 20, and `field` is the second scenario, in which
every node publishes. The same configuration name appears in more than one
campaign at a different Content Store size, so the name alone does not identify
a run: read `campaign` and `cs_max_entries` as well.

## per_run_metrics.csv

One row per simulation run, 1480 rows. `seed` is the RNG seed, and it also
fixes the workload, so a configuration and its age-transparent counterpart at
the same seed see exactly the same Interests. That is what makes the paired
tests in the paper legitimate.

All delivery-side rates share one denominator, the Data packets a consumer
received. `satisfaction` is the exception and is per Interest issued.
The three compromised sensors (0, 5, 30) are excluded from every consumer-side
rate: they request names that are never requested twice, so their traffic is
never served from a cache and never stale, and including it would dilute every
rate in the pollution regime without saying anything about caching. Energy is
summed over all 36 nodes, because every node spends it.

### Measured results

| column | meaning |
|---|---|
| `satisfaction` | Interests satisfied, over Interests issued |
| `cache_service` | share of deliveries answered by a Content Store |
| `valid_cache_service` | share answered by a Content Store and still inside the publisher's lifetime |
| `producer_service` | share answered by the publisher, that is `1 - cache_service` |
| `fresh_delivery` | share delivered inside the publisher's lifetime, from anywhere |
| `stale_delivery` | share delivered past the publisher's lifetime |
| `stale_cache_hits` | `cache_service` minus `valid_cache_service` |
| `latency_ms` | mean Interest-to-Data interval, over satisfied Interests |
| `hops` | mean hop count of a delivery |
| `energy_J` | field-wide radio energy drawn, 36 nodes on 50 J cells |
| `energy_per_node_J` | `energy_J` divided by `nodes` |
| `satisfied`, `issued` | the two counts the rates above are formed from |

`stale_cache_hits` equals `stale_delivery` in every row of this release. That
is not a duplicated column: the two are computed from different counters, and
their agreement is the statement that no delivery is ever stale unless a
Content Store answered it, which is what one expects when the publisher always
answers with a copy it has just made. A row where they disagree would mean a
stale copy reached a consumer from somewhere other than a cache.

### What the run was configured to do

These columns are read back out of each run's own scalar file, not out of the
ini. An ini assignment can be silently outranked by a NED assignment written
without `default()`, so the record of what a run actually did is the record the
run itself wrote.

| column | meaning |
|---|---|
| `scenario` | single-sink field, or the distributed field of the second scenario |
| `cs_max_entries` | Content Store capacity in items |
| `age_transparent` | whether a cached copy expires at the publisher's deadline |
| `age_mode` | `origin` reads a producer timestamp, `decrement` carries the residual lifetime hop by hop |
| `residual_header_bytes` | bytes charged to the frame for the link-local annotation |
| `at_nodes` | how many of the 36 sensors run the rule |
| `replacement_policy` | Content Store eviction rule |
| `placement_policy` | admission rule at the forwarder |
| `selector`, `expert_pool`, `fixed_expert` | the policy portfolio and the index held fixed in it |
| `declared_lifetimes_s` | the lifetime classes the publisher declares |
| `validity_scale` | factor by which the publisher under-declares the true lifetime |
| `version_interval_s` | version interval for the versioned-naming comparison, 0 when off |
| `cs_module`, `processor_module` | the modules that were instantiated |

A value of `mixed` means the sensors of that run did not agree, which is the
case in the partial-deployment configurations, where the rule is on at half the
field. Reporting one of the two values there would be a false statement about
the run. An empty cell means the run's scalar file does not record that
parameter, which happens when no module read it; it does not mean zero.

## per_run_by_regime.csv

The same delivery-side metrics, split by operating regime, 5920 rows. The
regimes are 0 stationary, 1 popularity drift, 2 cache pollution and 3 flash
crowd, and `regime_name` spells each one out. Summing a regime's counts back up
reproduces the corresponding row of `per_run_metrics.csv`.

## handoff_breakdown.csv

Deliveries grouped by how many Content Stores answered with the copy before it
arrived. This is the paper's independent variable. The counter saturates, so
the highest bucket means "that many hand-offs or more" and is flagged in the
`note` column.

## depth_breakdown.csv

Deliveries grouped by the consumer's hop distance from the publisher, measured
from the forwarding state actually installed, and split by operating regime.

## Reproducing

`analysis/reproduce.sh <results_dir>` recomputes the dataset and the headline
numbers from the raw scalar files. These CSVs are that same reduction, exported
for readers who would rather not run the simulator.
