"""Tests that the sklearn baselines and the GNN evaluator report the same metrics."""

import numpy as np
import pytest
import torch

from omicsgbench.baseline import compute_classification_metrics
from omicsgbench.evaluator import TBEvaluator

SHARED_METRICS = ['accuracy', 'precision', 'recall', 'auroc', 'f1_macro', 'f1_weighted']


@pytest.mark.parametrize('num_classes', [2, 4])
def test_baseline_metrics_match_gnn_evaluator(num_classes: int) -> None:
    rng = np.random.default_rng(0)
    # Imbalanced classes, so weighted and macro averages differ.
    labels = np.repeat(np.arange(num_classes), [40, 25, 10, 5][:num_classes])
    logits = rng.normal(size=(labels.size, num_classes)) + np.eye(num_classes)[labels]
    proba = np.exp(logits) / np.exp(logits).sum(axis=1, keepdims=True)

    evaluator = TBEvaluator(task='classification', num_classes=num_classes, metrics=SHARED_METRICS)
    evaluator.update(
        {'logits': torch.tensor(logits, dtype=torch.float32), 'labels': torch.tensor(labels)}
    )
    gnn = {name: float(value) for name, value in evaluator.compute().items()}

    # baseline.py passes the positive-class column for binary tasks.
    baseline = compute_classification_metrics(
        labels, proba.argmax(axis=1), proba[:, 1] if num_classes == 2 else proba
    )

    for name in SHARED_METRICS:
        assert baseline[name] == pytest.approx(gnn[name], abs=1e-5), name
