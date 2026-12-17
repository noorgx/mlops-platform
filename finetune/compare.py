"""Fine-tune vs prompting on the same eval set. Compares the LoRA-fine-tuned DistilBERT against zero-shot
prompting a small instruct model (Qwen2.5-0.5B-Instruct), on accuracy, latency and cost. This is the honest
tradeoff the MLOps platform exists to measure: a tiny fine-tuned model is far cheaper and faster to serve
than prompting an LLM, and here it is also more accurate on a narrow task.

Run: python finetune/compare.py
"""

from __future__ import annotations

import json
import os
import re
import time

import mlflow
import torch
from datasets import load_dataset
from peft import PeftModel
from sklearn.metrics import accuracy_score
from transformers import AutoModelForCausalLM, AutoModelForSequenceClassification, AutoTokenizer

LABELS = ["World", "Sports", "Business", "Sci/Tech"]
N = int(os.environ.get("N_COMPARE", "400"))
ADAPTER = "finetune/adapter"
BASE = "distilbert-base-uncased"
PROMPT_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


def eval_finetuned(texts: list[str], labels: list[int]) -> dict:
    tok = AutoTokenizer.from_pretrained(ADAPTER)
    base = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=4)
    model = PeftModel.from_pretrained(base, ADAPTER).to(DEVICE).eval()
    preds, t0 = [], time.perf_counter()
    with torch.no_grad():
        for t in texts:
            enc = tok(t, truncation=True, max_length=128, return_tensors="pt").to(DEVICE)
            preds.append(int(model(**enc).logits.argmax(-1)))
    secs = time.perf_counter() - t0
    return {"approach": "LoRA fine-tune (DistilBERT)", "accuracy": round(accuracy_score(labels, preds), 4),
            "latency_ms": round(secs / len(texts) * 1000, 1), "cost_note": "self-hosted; ~66M base, 1.2M trained params"}


def eval_prompting(texts: list[str], labels: list[int]) -> dict:
    tok = AutoTokenizer.from_pretrained(PROMPT_MODEL)
    model = AutoModelForCausalLM.from_pretrained(PROMPT_MODEL, torch_dtype=torch.float16).to(DEVICE).eval()
    options = ", ".join(f"{i}={lbl}" for i, lbl in enumerate(LABELS))
    preds, in_tokens, t0 = [], 0, time.perf_counter()
    with torch.no_grad():
        for t in texts:
            msgs = [{"role": "user", "content": f"Classify this news headline into one topic. Options: {options}. Reply with only the number.\n\n{t}"}]
            prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            enc = tok(prompt, return_tensors="pt").to(DEVICE)
            in_tokens += enc.input_ids.shape[1]
            out = model.generate(**enc, max_new_tokens=4, do_sample=False, pad_token_id=tok.eos_token_id)
            text = tok.decode(out[0][enc.input_ids.shape[1]:], skip_special_tokens=True)
            m = re.search(r"[0-3]", text)
            preds.append(int(m.group()) if m else 0)
    secs = time.perf_counter() - t0
    # Cost estimate if this were a hosted LLM at ~$0.5/1M input tokens (illustrative).
    est_cost = in_tokens / 1_000_000 * 0.5
    return {"approach": "Zero-shot prompting (Qwen2.5-0.5B-Instruct)", "accuracy": round(accuracy_score(labels, preds), 4),
            "latency_ms": round(secs / len(texts) * 1000, 1), "cost_note": f"~{in_tokens} input tokens; ${est_cost:.4f} at $0.5/1M (hosted)"}


def main() -> None:
    ds = load_dataset("fancyzhx/ag_news")["test"].shuffle(seed=7).select(range(N))
    texts, labels = list(ds["text"]), list(ds["label"])
    results = [eval_finetuned(texts, labels), eval_prompting(texts, labels)]
    os.makedirs("reports", exist_ok=True)
    with open("reports/compare.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n=== fine-tune vs prompting (same eval set, N={N}) ===")
    for r in results:
        print(f"  {r['approach']:<45} acc {r['accuracy']:.4f}  {r['latency_ms']:>7.1f} ms/ex  | {r['cost_note']}")
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    mlflow.set_experiment("text-classifier")
    with mlflow.start_run(run_name="compare"):
        for r in results:
            tag = "finetune" if "LoRA" in r["approach"] else "prompting"
            mlflow.log_metric(f"{tag}_accuracy", r["accuracy"])
            mlflow.log_metric(f"{tag}_latency_ms", r["latency_ms"])


if __name__ == "__main__":
    main()
