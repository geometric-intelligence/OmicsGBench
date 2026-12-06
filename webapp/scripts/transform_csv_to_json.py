#!/usr/bin/env python3
"""Build the leaderboard's results.json from the k-fold results CSV.

Each CSV row is one (dataset, node selection method, node sample ratio, graph construction,
readout, model) cell: the selected hyperparameter configuration's <split>_<metric>_mean and
<split>_<metric>_std over the folds. Baselines (SVM, Elastic Net) use no graph and no readout, so
their graph_construction and readout are 'none'. If a cell has several rows, the one with the best
mean validation macro F1 is kept.

Run from webapp/ as ``make results`` (the committed results/website_results_camera_ready.csv) or
``make results CSV=/path/to/website_results.csv``.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
from pathlib import Path
from typing import Final

import pandas as pd

REPO_ROOT: Final = Path(__file__).resolve().parents[2]
DEFAULT_CSV: Final = REPO_ROOT / 'results' / 'website_results_camera_ready.csv'
OUTPUT_PATH: Final = REPO_ROOT / 'webapp' / 'public' / 'data' / 'results.json'

MODEL_NAMES: Final[dict[str, str]] = {
    'gatv4': 'MLA-GNN',
    'gatv2': 'GATv2',
    'gcn': 'GCN',
    'gin': 'GIN',
    'sage': 'GraphSAGE',
    'sagn': 'SAGN',
    'mlp': 'MLP',
    'chebnet': 'ChebNet',
    'gps': 'GPS',
    'elastic_net': 'ElasticNet',
    'calibrated_svm': 'SVM',
}
READOUTS: Final[dict[str, str]] = {
    'omics_readout': 'OmicsReadOut',
    'no_readout': 'NoReadOut',
    'none': 'baseline',
}
GRAPHS: Final[dict[str, str]] = {'string': 'string', 'wgcna': 'wgcna', 'none': 'baseline'}

CELL_COLUMNS: Final = (
    'dataset',
    'node_selection_method',
    'node_sample_ratio',
    'graph_construction',
    'readout',
    'model',
)
# Precision and recall are left out: the camera-ready baseline rows average them by class support,
# the GNN evaluator macro-averages them, so they are not comparable across model families.
METRICS: Final = (
    'val_f1_macro',
    'test_f1_macro',
    'test_f1_weighted',
    'test_accuracy',
    'test_auroc',
)

type Entry = dict[str, str | float | int]


def ratio_key(value: object) -> str:
    """'full' (every feature) stays distinct from 1.0 (as many features as training samples)."""
    return 'full' if str(value) == 'full' else str(float(value))  # type: ignore[arg-type]


def load(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path, keep_default_na=False, na_values=[''])
    missing = [
        c
        for c in (
            *CELL_COLUMNS,
            'n_folds',
            *(f'{m}_{s}' for m in METRICS for s in ('mean', 'std')),
        )
        if c not in df.columns
    ]
    if missing:
        raise ValueError(f'{csv_path}: missing columns {missing}')
    for column, known in (
        ('model', MODEL_NAMES),
        ('readout', READOUTS),
        ('graph_construction', GRAPHS),
    ):
        unknown = sorted(set(df[column]) - known.keys())
        if unknown:
            raise ValueError(f'{csv_path}: unknown {column} values {unknown}')
    df['node_sample_ratio'] = df['node_sample_ratio'].map(ratio_key)
    best = df.loc[df.groupby(list(CELL_COLUMNS))['val_f1_macro_mean'].idxmax()]
    print(f'Loaded {len(df)} rows from {csv_path}, {len(best)} cells')
    return best


def to_entry(row: pd.Series) -> tuple[str, Entry]:
    model = MODEL_NAMES[row['model']]
    readout = READOUTS[row['readout']]
    graph = GRAPHS[row['graph_construction']]
    ratio: str = row['node_sample_ratio']

    graph_config = f'{row["dataset"]}|{ratio}|{row["node_selection_method"]}|{readout}'
    if graph != 'baseline':
        graph_config += f'|{graph}'
    entry: Entry = {
        'graph_config': graph_config,
        'model': model,
        'dataset': row['dataset'],
        'readout': readout,
        'node_sample_ratio': ratio if ratio == 'full' else float(ratio),
        'method': row['node_selection_method'],
        'adjacency_method': graph,
        'n_folds': int(row['n_folds']),
    }
    for metric in METRICS:
        mean, std = float(row[f'{metric}_mean']), float(row[f'{metric}_std'])
        if not (math.isfinite(mean) and math.isfinite(std)):
            raise ValueError(f'{graph_config}|{model}: non-finite {metric} ({mean} ± {std})')
        entry[metric], entry[f'{metric}_std'] = mean, std
    return f'{graph_config}|{model}', entry


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        'csv',
        type=Path,
        nargs='?',
        default=DEFAULT_CSV,
        help='k-fold results CSV, one row per leaderboard cell (default: %(default)s)',
    )
    parser.add_argument('--output', type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()

    results = dict(to_entry(row) for _, row in load(args.csv).iterrows())

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, 'w') as f:
        json.dump(results, f, indent=2, allow_nan=False)
        f.write('\n')

    cells = collections.Counter((e['dataset'], e['readout']) for e in results.values())
    print(f'Wrote {len(results)} entries to {args.output}')
    for (dataset, readout), count in sorted(cells.items()):
        print(f'  {dataset:<14} {readout:<13} {count}')
    print(f'  folds: {sorted({e["n_folds"] for e in results.values()})}')
    print(f'  models: {sorted({e["model"] for e in results.values()})}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
