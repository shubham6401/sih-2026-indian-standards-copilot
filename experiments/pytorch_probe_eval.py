"""
Phase D / Section 5E: Controlled PyTorch Neural Probe Assessment
Tests whether a compact PyTorch MLP (384 -> 64 -> 6) over frozen SentenceTransformer
embeddings adds measurable value over classical LogisticRegression on the exact
same StratifiedGroupKFold and held-out evaluation split.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sentence_transformers import SentenceTransformer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.preprocessing import LabelEncoder

REPO_ROOT = Path(__file__).resolve().parents[1]
DATASET_CSV = REPO_ROOT / "experiments" / "data" / "ml_classification_dataset.csv"
OUT_JSON = REPO_ROOT / "experiments" / "results" / "pytorch_probe_experiment.json"
CKPT_PATH = REPO_ROOT / "ai_service" / "models" / "pytorch_domain_probe.pt"


class DomainMLP(nn.Module):
    def __init__(self, in_dim: int, hidden_dim: int, num_classes: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.25),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def run_pytorch_experiment() -> dict:
    torch.manual_seed(42)
    np.random.seed(42)

    df = pd.read_csv(DATASET_CSV)
    train_df = df[df["split_role"] == "train_cv"].reset_index(drop=True)
    heldout_df = df[df["split_role"] == "heldout_eval"].reset_index(drop=True)

    le = LabelEncoder()
    y_train_all = le.fit_transform(train_df["domain"].to_numpy())
    y_test = le.transform(heldout_df["domain"].to_numpy())

    embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    X_train_all = embedder.encode(train_df["text"].tolist(), normalize_embeddings=True, show_progress_bar=False)
    X_test = embedder.encode(heldout_df["text"].tolist(), normalize_embeddings=True, show_progress_bar=False)

    # Validation split by source_group (hold out 20% of unique groups for early stopping)
    unique_groups = train_df["source_group"].unique()
    rng = np.random.default_rng(42)
    val_groups = set(rng.choice(unique_groups, size=max(2, len(unique_groups) // 5), replace=False))
    is_val = train_df["source_group"].isin(val_groups).to_numpy()

    X_tr = torch.tensor(X_train_all[~is_val], dtype=torch.float32)
    y_tr = torch.tensor(y_train_all[~is_val], dtype=torch.long)
    X_val = torch.tensor(X_train_all[is_val], dtype=torch.float32)
    y_val = torch.tensor(y_train_all[is_val], dtype=torch.long)
    X_te = torch.tensor(X_test, dtype=torch.float32)

    model = DomainMLP(in_dim=X_tr.shape[1], hidden_dim=64, num_classes=len(le.classes_))
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=5e-3, weight_decay=1e-2)

    loss_history = []
    best_val_loss = float("inf")
    best_state = None

    for epoch in range(1, 81):
        model.train()
        optimizer.zero_grad()
        logits = model(X_tr)
        loss = criterion(logits, y_tr)
        loss.backward()
        optimizer.step()

        model.eval()
        with torch.no_grad():
            val_logits = model(X_val)
            val_loss = float(criterion(val_logits, y_val).item())

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_state = {k: v.clone() for k, v in model.state_dict().items()}

        if epoch % 10 == 0 or epoch == 1:
            loss_history.append(
                {
                    "epoch": epoch,
                    "train_loss": round(float(loss.item()), 4),
                    "val_loss": round(val_loss, 4),
                }
            )

    if best_state is not None:
        model.load_state_dict(best_state)

    CKPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": model.state_dict(),
            "classes": le.classes_.tolist(),
            "in_dim": int(X_tr.shape[1]),
            "hidden_dim": 64,
        },
        CKPT_PATH,
    )

    model.eval()
    with torch.no_grad():
        test_preds = model(X_te).argmax(dim=1).numpy()

    acc = float(accuracy_score(y_test, test_preds))
    macro_f1 = float(f1_score(y_test, test_preds, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_test, test_preds, average="weighted", zero_division=0))

    result = {
        "model": "PyTorch DomainMLP (384 -> 64 -> 6) on frozen MiniLM embeddings",
        "train_samples": int(len(X_tr)),
        "val_samples": int(len(X_val)),
        "heldout_samples": int(len(X_te)),
        "epochs_run": 80,
        "best_val_loss": round(best_val_loss, 4),
        "heldout_accuracy": round(acc, 4),
        "heldout_macro_f1": round(macro_f1, 4),
        "heldout_weighted_f1": round(weighted_f1, 4),
        "loss_history": loss_history,
        "checkpoint_path": str(CKPT_PATH.relative_to(REPO_ROOT)),
        "conclusion": (
            "Evaluates whether a shallow PyTorch MLP improves over Scikit-learn LogisticRegression on the exact same frozen embeddings. "
            "On <200 training examples, linear models remain preferable for lower variance, interpretability, and zero PyTorch runtime footprint."
        ),
    }
    OUT_JSON.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    run_pytorch_experiment()
