#!/usr/bin/env python3
"""Build the Explorer's stats.json from the output of tutorials/dataset_stats_analysis.py.

Sources are the per-dataset CSVs the script writes (by default the committed
stats/<dataset>/graph_stats_comprehensive.csv) or the stats.json it writes for the webapp.

Browsers reject the NaN/Infinity literals Python's json module writes (homophily is undefined on
edgeless graphs), so non-finite values become null.

With NetworkX < 3.7 the generator failed on every edgeless graph and wrote all-zero stats with
num_nodes = 0. Node selection does not depend on the threshold, so those entries are rebuilt from
the node count of the same (dataset, ratio, method, graph) at another threshold, matching what the
fixed generator writes.

Run from webapp/ as ``make stats`` or ``make stats STATS=/path/to/stats.json``.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import math
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = REPO_ROOT / 'webapp' / 'public' / 'data' / 'stats.json'
DEFAULT_SOURCES = sorted((REPO_ROOT / 'stats').glob('*/graph_stats_comprehensive.csv'))

KEY_FIELDS = ('dataset', 'node_sample_ratio', 'method', 'adj_thresh', 'adjacency_method')
METRIC_FIELDS = (
    'num_nodes',
    'num_edges',
    'avg_degree',
    'density_pct',
    'largest_cc_ratio_pct',
    'num_connected_components',
    'degree_std',
    'homophily',
    'clustering_coefficient',
    'diameter',
    'modularity',
)
STRING_FIELDS = frozenset({'dataset', 'node_sample_ratio', 'method', 'adjacency_method'})
INT_FIELDS = frozenset({'num_nodes', 'num_edges', 'num_connected_components'})

type Stats = dict[str, dict[str, Any]]


def _parse_csv_value(field: str, value: str) -> str | int | float:
    if field in STRING_FIELDS:
        return value
    return int(value) if field in INT_FIELDS else float(value)


def load_csv(path: Path) -> Stats:
    """Read graph_stats_comprehensive.csv, keyed like the script's stats.json."""
    with open(path, newline='') as f:
        rows = list(csv.DictReader(f))
    return {
        '|'.join(row[f] for f in KEY_FIELDS): {f: _parse_csv_value(f, v) for f, v in row.items()}
        for row in rows
    }


def load(sources: list[Path]) -> Stats:
    stats: Stats = {}
    for source in sources:
        loaded = load_csv(source) if source.suffix == '.csv' else json.loads(source.read_text())
        duplicates = stats.keys() & loaded.keys()
        if duplicates:
            raise ValueError(
                f'{source}: keys already read from another source: {sorted(duplicates)[:3]}'
            )
        stats |= loaded
    return stats


def _finite_or_none(value: Any) -> Any:
    return None if isinstance(value, float) and not math.isfinite(value) else value


def sanitize(stats: Stats) -> tuple[Stats, collections.Counter[str]]:
    """Replace non-finite metrics with None and check every key matches its entry's fields."""
    nulls: collections.Counter[str] = collections.Counter()
    sanitized: Stats = {}
    for key, entry in stats.items():
        missing = [f for f in (*KEY_FIELDS, *METRIC_FIELDS) if f not in entry]
        if missing:
            raise ValueError(f'{key}: missing fields {missing}')
        dataset, ratio, method, threshold, adjacency_method = key.split('|')
        if (dataset, ratio, method, adjacency_method) != (
            entry['dataset'],
            str(entry['node_sample_ratio']),
            entry['method'],
            entry['adjacency_method'],
        ) or float(threshold) != float(entry['adj_thresh']):
            raise ValueError(f'{key}: key does not match the entry fields')
        # Fixed field order, so CSV and JSON sources produce the same file.
        fields = (
            *METRIC_FIELDS,
            *KEY_FIELDS,
            *(f for f in entry if f not in METRIC_FIELDS + KEY_FIELDS),
        )
        clean = {field: _finite_or_none(entry[field]) for field in fields}
        nulls.update(f for f in METRIC_FIELDS if clean[f] is None and entry[f] is not None)
        sanitized[key] = clean
    return sanitized, nulls


def _cell(entry: dict[str, Any]) -> tuple[str, str, str, str]:
    return (
        entry['dataset'],
        str(entry['node_sample_ratio']),
        entry['method'],
        entry['adjacency_method'],
    )


def backfill_edgeless(stats: Stats) -> int:
    """Rebuild the num_nodes = 0 entries as edgeless graphs on the cell's node set."""
    node_counts: dict[tuple[str, str, str, str], set[int]] = collections.defaultdict(set)
    for entry in stats.values():
        if entry['num_nodes']:
            node_counts[_cell(entry)].add(entry['num_nodes'])

    rebuilt = 0
    for key, entry in stats.items():
        if entry['num_nodes'] or entry['num_edges']:
            continue
        counts = node_counts.get(_cell(entry), set())
        if len(counts) != 1:
            raise ValueError(
                f'{key}: cannot infer the node count from other thresholds ({counts})'
            )
        num_nodes = next(iter(counts))
        entry.update(
            num_nodes=num_nodes,
            avg_degree=0.0,
            density_pct=0.0,
            largest_cc_ratio_pct=100 / num_nodes,
            num_connected_components=num_nodes,
            degree_std=0.0,
            homophily=None,
            clustering_coefficient=0.0,
            diameter=0.0,
            modularity=0.0,
        )
        rebuilt += 1
    return rebuilt


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        'sources',
        type=Path,
        nargs='*',
        default=DEFAULT_SOURCES,
        help='graph_stats_comprehensive.csv files or a stats.json from dataset_stats_analysis.py '
        '(default: stats/*/graph_stats_comprehensive.csv)',
    )
    parser.add_argument('--output', type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    if not args.sources:
        parser.error('no sources given and no stats/*/graph_stats_comprehensive.csv found')

    stats, nulls = sanitize(load(args.sources))
    rebuilt = backfill_edgeless(stats)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, 'w') as f:
        json.dump(stats, f, indent=2, allow_nan=False)
        f.write('\n')

    cells = collections.Counter((e['dataset'], e['adjacency_method']) for e in stats.values())
    print(f'Wrote {len(stats)} entries to {args.output}')
    for (dataset, adjacency_method), count in sorted(cells.items()):
        print(f'  {dataset:<14} {adjacency_method:<7} {count}')
    for field, count in sorted(nulls.items()):
        print(f'  {field}: {count} non-finite values -> null')
    if rebuilt:
        print(f'  {rebuilt} edgeless entries with num_nodes = 0 rebuilt from the other thresholds')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
