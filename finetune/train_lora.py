"""LoRA fine-tune of a small text classifier (DistilBERT) on a topic-classification dataset, logged to
MLflow. Fine-tuning only the LoRA adapters keeps the trainable parameters and the artifact tiny while the
base model stays frozen. The adapter and metrics are registered so the serving platform could load it the
same way it loads the churn model.

Run: python finetune/train_lora.py
"""

from __future__ import annotations

import os
import time

import mlflow
import numpy as np
import torch
from datasets import load_dataset
from peft import LoraConfig, TaskType, get_peft_model
from sklearn.metrics import accuracy_score, f1_score
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    Trainer,
    TrainingArguments,
)

BASE = "distilbert-base-uncased"
LABELS = ["World", "Sports", "Business", "Sci/Tech"]
N_TRAIN = int(os.environ.get("N_TRAIN", "6000"))
N_TEST = int(os.environ.get("N_TEST", "2000"))
OUT = "finetune/adapter"


def main() -> dict:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"device: {device} ({torch.cuda.get_device_name(0) if device == 'cuda' else 'cpu'})")
    ds = load_dataset("fancyzhx/ag_news")
    train = ds["train"].shuffle(seed=7).select(range(N_TRAIN))
    test = ds["test"].shuffle(seed=7).select(range(N_TEST))

    tok = AutoTokenizer.from_pretrained(BASE)

    def tokenize(batch):
        return tok(batch["text"], truncation=True, max_length=128)

    train_t = train.map(tokenize, batched=True, remove_columns=["text"])
    test_t = test.map(tokenize, batched=True, remove_columns=["text"])

    model = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=4)
    lora = LoraConfig(task_type=TaskType.SEQ_CLS, r=16, lora_alpha=32, lora_dropout=0.1, target_modules=["q_lin", "v_lin"])
    model = get_peft_model(model, lora)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"LoRA trainable params: {trainable:,} / {total:,} ({100 * trainable / total:.2f}%)")

    def metrics(eval_pred):
        logits, labels = eval_pred
        preds = np.argmax(logits, axis=1)
        return {"accuracy": accuracy_score(labels, preds), "f1_macro": f1_score(labels, preds, average="macro")}

    args = TrainingArguments(
        output_dir="finetune/runs",
        num_train_epochs=3,
        per_device_train_batch_size=32,
        per_device_eval_batch_size=64,
        learning_rate=2e-4,
        eval_strategy="epoch",
        save_strategy="no",
        logging_steps=50,
        fp16=(device == "cuda"),
        report_to=[],
    )
    trainer = Trainer(model=model, args=args, train_dataset=train_t, eval_dataset=test_t,
                      data_collator=DataCollatorWithPadding(tok), compute_metrics=metrics)
    t0 = time.perf_counter()
    trainer.train()
    train_secs = time.perf_counter() - t0
    ev = trainer.evaluate()

    # Inference latency on the eval set (single-example, as a service would see it).
    model.eval()
    sample = test.select(range(200))
    t0 = time.perf_counter()
    with torch.no_grad():
        for ex in sample:
            enc = tok(ex["text"], truncation=True, max_length=128, return_tensors="pt").to(model.device)
            model(**enc)
    latency_ms = (time.perf_counter() - t0) / len(sample) * 1000

    model.save_pretrained(OUT)
    tok.save_pretrained(OUT)

    result = {
        "accuracy": round(float(ev["eval_accuracy"]), 4),
        "f1_macro": round(float(ev["eval_f1_macro"]), 4),
        "train_seconds": round(train_secs, 1),
        "latency_ms_per_example": round(latency_ms, 2),
        "trainable_params": trainable,
        "trainable_pct": round(100 * trainable / total, 3),
    }
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    mlflow.set_experiment("text-classifier")
    with mlflow.start_run(run_name="lora-distilbert"):
        mlflow.log_params({"base": BASE, "method": "lora", "r": 16, "epochs": 3, "n_train": N_TRAIN})
        mlflow.log_metrics(result)
        mlflow.log_artifacts(OUT, artifact_path="adapter")
    import json

    os.makedirs("reports", exist_ok=True)
    with open("reports/lora-result.json", "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    main()
