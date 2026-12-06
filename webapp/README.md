# OmicsGBench Webapp

Static website for the OmicsGBench leaderboard and dataset explorer, served at [omicsgbench.github.io](https://omicsgbench.github.io). Built with Astro, React, and Plotly.js.

## Architecture

```
webapp/
├── public/data/           # JSON data files served at /data/*
│   ├── results.json       # Benchmark results for all models
│   └── stats.json         # Graph statistics for all configurations
├── src/
│   ├── pages/             # Astro pages (routes)
│   │   ├── index.astro    # Leaderboard (/)
│   │   └── explorer.astro # Dataset Explorer (/explorer)
│   ├── components/        # UI components
│   │   ├── Leaderboard.tsx   # React: filters, table, charts
│   │   ├── Explorer.tsx      # React: sliders, 9-chart grid
│   │   ├── Logo.tsx          # React: SVG logo
│   │   ├── Header.astro      # Astro: page header
│   │   ├── Citation.astro    # Astro: paper links + BibTeX with copy button
│   │   └── Footer.astro      # Astro: page footer
│   ├── lib/               # Utilities
│   │   ├── types.ts       # TypeScript interfaces
│   │   ├── constants.ts   # Datasets, models, colors
│   │   ├── paper.ts       # Paper metadata, links, BibTeX (citation block + meta tags)
│   │   └── data.ts        # Data processing functions
│   ├── layouts/
│   │   └── Layout.astro   # Base HTML layout
│   └── styles/
│       └── global.css     # Tailwind + custom styles
└── dist/                  # Build output (static files)
```

### How It Works

1. **Build time**: Astro generates static HTML for each page
2. **Runtime**: React components hydrate client-side with `client:only="react"`
3. **Data**: JSON files in `public/data/` are fetched by React components on mount
4. **Charts**: Plotly.js renders interactive visualizations

The site is fully static — no server required. All interactivity runs in the browser.

Every page ends with the citation block, and `Layout.astro` emits Google Scholar `citation_*`, Open Graph, and canonical-URL tags. All of them read `src/lib/paper.ts`, so update the paper metadata there.

## Development

```bash
# Install dependencies
curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
source ~/.bashrc
source ~/.profile
nvm install --lts
make install

# Start dev server (http://localhost:4321)
make dev

# Type check
make lint

# Build for production
make build

# Preview production build
make preview
```

## Deployment

The site is served by GitHub Pages at <https://omicsgbench.github.io>. It's a root-level site (`site: 'https://omicsgbench.github.io'` in `astro.config.mjs`, no `base`), so the build output lives on the `main` branch of [`omicsgbench/omicsgbench.github.io`](https://github.com/omicsgbench/omicsgbench.github.io). That repo holds only built files; the source stays here.

### From your machine

Clone the Pages repo next to this one, then deploy:

```bash
git clone https://github.com/omicsgbench/omicsgbench.github.io.git ../../omicsgbench.github.io  # once
make deploy
```

`make deploy` typechecks, builds, replaces everything in the clone except `.git` with `dist/`, commits as `Deploy OmicsGBench@<sha>` (with a `-dirty` suffix for uncommitted changes), and pushes to `main`. Pass `PAGES_REPO=/path/to/clone` to use a clone somewhere else. The site updates a minute or two after the push.

You need push access to `omicsgbench/omicsgbench.github.io`: sign in as `omicsgbench`, or have that account add you under Settings → Collaborators. If <https://omicsgbench.github.io> doesn't come up after the first push, the `omicsgbench` account has to set Settings → Pages → Source to "Deploy from a branch", `main`, `/ (root)`.

### From GitHub Actions

The [Deploy Website](../.github/workflows/deploy-website.yml) workflow does the same from CI when triggered manually (`gh workflow run deploy-website.yml`). It needs a deploy key:

1. Generate a key pair: `ssh-keygen -t ed25519 -N "" -C omicsgbench-website -f deploy_key`.
2. In `omicsgbench/omicsgbench.github.io` → Settings → Deploy keys, add `deploy_key.pub` with **write access**.
3. In `geometric-intelligence/OmicsGBench` → Settings → Secrets and variables → Actions, add the private key `deploy_key` as `WEBSITE_DEPLOY_KEY`.

### Other hosts

The `dist/` directory contains all static files and can be served from any static host (Vercel, Netlify, any web server). Pages and data are referenced with root-absolute paths (`/explorer`, `/data/*.json`), so serve the site from the root of a domain. Serving it under a subpath also requires setting `base` in `astro.config.mjs`.

## Updating Data

`make build` never regenerates data: builds and deploys always use the committed `public/data/*.json`. Both files are generated from committed sources at the repo root:

| Site file                  | Source                                          | Rebuild        |
| -------------------------- | ----------------------------------------------- | -------------- |
| `public/data/stats.json`   | `stats/<dataset>/graph_stats_comprehensive.csv` | `make stats`   |
| `public/data/results.json` | `results/website_results_camera_ready.csv`      | `make results` |

The Explorer and Leaderboard derive their datasets, ratios, thresholds, and readouts from those files, so new values show up without code changes.

### Graph statistics (`stats.json`)

The `tutorials/dataset_stats_analysis.py` script computes graph statistics for all parameter combinations. It writes one CSV per dataset to `stats/<dataset>/graph_stats_comprehensive.csv` at the repo root, wherever it is run from, plus a `stats.json` with every dataset. Graphs are the fold-0 training graphs of the 5-fold rotation (see the script docstring).

**Prerequisites:**

The script needs the full `omicsgbench` Python environment with PyTorch. Set it up as described under Installation in the [main README](../README.md#installation).

**Run the script:**

```bash
# Generate stats for both graph construction methods (PPI + co-expression)
python tutorials/dataset_stats_analysis.py --adjacency-method string wgcna
cd webapp && make stats
```

**Note:** If the environment is not properly set up, some selection methods (like `distance_correlation`) may not have data available in the webapp.

This will:

1. Load datasets using the HFOmicsDataset loader
2. Compute graph statistics for all parameter combinations
3. Save one CSV per dataset to `stats/` and a `stats.json` to `webapp/public/data/`
4. `make stats` then rebuilds `public/data/stats.json` from the CSVs in its canonical form

**Parameters computed:**

| Parameter            | Values                                                                    |
| -------------------- | ------------------------------------------------------------------------- |
| Datasets             | `motrpac`, `tuberculosis`, `parkinsons`, `addneuromed`, `smoking`, `brca` |
| Node sample ratios   | `full`, `1.0`, `0.5`, `0.3` (`n_nodes = n_train / ratio`; `full` = all)   |
| Selection methods    | `variance`, `correlation`, `distance_correlation`, `random`               |
| Adjacency thresholds | 10 values from 0.0 to 1.0                                                 |
| Graph construction   | `string` (PPI Network), `wgcna` (Co-expression)                           |

**Metrics computed per graph** (self-loops removed; LCC = largest connected component):

- `num_nodes` — Number of nodes (features)
- `num_edges` — Number of edges
- `density_pct` — Graph density (%)
- `avg_degree` — Average node degree
- `degree_std` — Standard deviation of degrees
- `num_connected_components` — Number of connected components
- `largest_cc_ratio_pct` — LCC size / total nodes (%)
- `homophily` — Feature homophily: mean Pearson correlation, over edges, of the two endpoints' training-sample profiles (`null` on edgeless graphs)
- `clustering_coefficient` — Average clustering of the LCC (10,000-sample estimate)
- `diameter` — Diameter of the LCC (2-sweep lower bound)
- `modularity` — Louvain modularity of the LCC

**Expected runtime:** Varies based on number of parallel jobs and dataset sizes.

**Installing stats computed elsewhere** (e.g. on a cluster): copy the CSVs into `stats/<dataset>/` and run `make stats`, or install the run's `stats.json` directly:

```bash
make stats STATS=/path/to/stats.json
```

[`scripts/import_stats.py`](scripts/import_stats.py) reads the CSVs or a `stats.json`, checks that every key matches its entry's fields, and writes `NaN`/`Infinity` as `null`, which browsers' `JSON.parse` would otherwise reject. Both inputs give the same file. Files from runs with NetworkX < 3.7 have all-zero entries (`num_nodes: 0`) for every edgeless graph, because modularity divided by zero. The importer rebuilds those from the node count at the other thresholds, matching what the current script writes. When installing a `stats.json`, also update the CSVs in `stats/` so the two stay in sync.

### Leaderboard results (`results.json`)

```bash
make results PYTHON=/path/to/env/python                 # results/website_results_camera_ready.csv
make results CSV=/path/to/website_results.csv PYTHON=...  # another export
```

[`scripts/transform_csv_to_json.py`](scripts/transform_csv_to_json.py) needs pandas. It reads the k-fold results CSV: one row per (dataset, node selection method, node sample ratio, graph construction, readout, model) with `<split>_<metric>_mean` / `<split>_<metric>_std` over the folds, GNNs, MLP and baselines together (baselines have `graph_construction` and `readout` set to `none`). If a cell has several rows, it keeps the one with the best mean validation macro F1. Unknown models, readouts or graphs and non-finite metrics are errors. The leaderboard then picks the best entry per model and dataset by the "Rank Models By" metric, for GNNs and baselines alike, and draws the fold std as error bars. A pre-built file can also be copied to `public/data/results.json` directly.

The leaderboard leaves out the CSV's precision and recall columns: for the camera-ready baselines they are averaged by class support, while the GNN evaluator macro-averages them. `omicsgbench/baseline.py` now macro-averages them too, so later exports can include them.

To publish, commit the new JSON files, then run `make deploy` (see [Deployment](#deployment)).

### JSON File Structure

**`public/data/results.json`** — Benchmark results, mean and std over the folds:

```json
{
  "addneuromed|0.3|correlation|NoReadOut|string|ChebNet": {
    "graph_config": "addneuromed|0.3|correlation|NoReadOut|string",
    "model": "ChebNet",
    "dataset": "addneuromed",
    "readout": "NoReadOut",
    "node_sample_ratio": 0.3,
    "method": "correlation",
    "adjacency_method": "string",
    "n_folds": 5,
    "val_f1_macro": 0.4466,
    "val_f1_macro_std": 0.0143,
    "test_f1_macro": 0.3699,
    "test_f1_macro_std": 0.0497,
    "test_f1_weighted": 0.3774,
    "test_f1_weighted_std": 0.05,
    "test_accuracy": 0.3812,
    "test_accuracy_std": 0.0466,
    "test_auroc": 0.5356,
    "test_auroc_std": 0.0319
  }
}
```

**`public/data/stats.json`** — Graph statistics:

```json
{
  "motrpac|0.5|variance|0.44|string": {
    "num_nodes": 784,
    "num_edges": 6889,
    "avg_degree": 17.57,
    "density_pct": 2.24,
    "largest_cc_ratio_pct": 91.33,
    "num_connected_components": 66,
    "degree_std": 22.85,
    "homophily": 0.43,
    "clustering_coefficient": 0.38,
    "diameter": 8.0,
    "modularity": 0.41,
    "dataset": "motrpac",
    "node_sample_ratio": "0.5",
    "method": "variance",
    "adj_thresh": 0.44,
    "adjacency_method": "string"
  }
}
```

### Key Format

Results key: `{dataset}|{ratio}|{method}|{readout}|{adjacency_method}|{model}`, or `{dataset}|{ratio}|{method}|baseline|{model}` for baselines, which use no graph
Stats key: `{dataset}|{ratio}|{method}|{threshold}|{adjacency_method}`

Where:

- `dataset`: `motrpac`, `addneuromed`, `parkinsons`, `brca`, `tuberculosis`, or `smoking`
- `ratio`: node sample ratio n_train / p. Results use `1.0`, `0.8`, `0.5`, `0.3`; stats use `full` (every feature), `1.0`, `0.5`, `0.3`
- `method`: `variance`, `correlation`, `distance_correlation`, or `random`
- `threshold`: adjacency threshold (0.0–1.0)
- `readout`: `OmicsReadOut` (MLP readout), `NoReadOut` (mean pooling), or `baseline`
- `adjacency_method`: `string` (PPI Network) or `wgcna` (Co-expression)
- `model`: `SVM`, `ElasticNet`, `MLP`, `MLA-GNN` (the `gatv4` config), `GATv2`, `GIN`, `GCN`, `GraphSAGE`, `SAGN`, `ChebNet`, `GPS`

## Tech Stack

- **[Astro](https://astro.build/)** — Static site generator
- **[React](https://react.dev/)** — Interactive components (islands)
- **[Plotly.js](https://plotly.com/javascript/)** — Charts
- **[Tailwind CSS](https://tailwindcss.com/)** — Styling
- **[GitHub Pages](https://pages.github.com/)** — Hosting
