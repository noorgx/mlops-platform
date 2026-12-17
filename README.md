# MLOps platform

A churn model that trains, serves, watches itself for drift, and retrains, plus a LoRA fine-tune measured against prompting. The loop is closed: a drifted batch triggers a retrain, and only a model that beats the current champion reaches production.

Showcase project. Numbers below are measured on this repo, not client results.

## What it does

- **Feature store (Feast).** One feature list feeds both training and serving, so the model sees the same columns in both. Offline store does point-in-time joins; online store answers by `customer_id` in one call.
- **Training (Prefect + LightGBM).** Pulls a point-in-time training frame from Feast, trains, logs to MLflow, registers a new `churn-model` version.
- **Registry governance (MLflow).** A new version becomes `champion` only if its AUC beats the current champion. Serving loads `@champion`, so promotion needs no code deploy and a worse model never goes live.
- **Serving (BentoML).** Takes a `customer_id`, reads online features from Feast, returns a churn probability, decision and model version.
- **Drift to retrain (Evidently + PSI).** Compares a production batch to the training reference. Enough drift triggers a retrain on combined data, which still goes through champion gating.
- **Fine-tune vs prompting (PEFT LoRA).** Fine-tunes DistilBERT with LoRA on a text task and compares it with zero-shot prompting a small LLM, on the same eval set.

## Measured results

Churn model (synthetic telco churn, 8,000 rows, churn rate 0.24):

| Metric | Value |
|---|---|
| Champion AUC | 0.740 |
| Accuracy | 0.76 |
| Serving response | churn probability + decision + model version |

Closed loop (drift -> retrain -> gate):

| Batch | Drift share | PSI flags | Retrain | Promoted |
|---|---|---|---|---|
| Clean | 0.00 | none | no | n/a |
| Drifted | 0.50 | monthly_charge 0.66, support_tickets 1.05, payment_failures 0.65 | yes (v3, AUC 0.7397) | no (0.7397 <= 0.7400 champion) |

The drifted retrain did not beat the champion, so the champion stayed. That is the point of the gate.

Fine-tune vs prompting (AG News, 4-class, same 400-example eval set, RTX GPU):

| Approach | Accuracy | Latency | Cost note |
|---|---|---|---|
| LoRA fine-tune (DistilBERT) | 0.908 | 5.6 ms/example | self-hosted; trained 1.31% of params (888K), 107s to train |
| Zero-shot prompting (Qwen2.5-0.5B-Instruct) | 0.263 | 79.4 ms/example | ~47K input tokens; $0.024 at $0.5/1M hosted |

For a narrow, high-volume task with a fixed label set, the tiny fine-tuned model wins on accuracy, latency and cost. A frontier model prompted would raise accuracy but at far higher per-call latency and cost; the fine-tune is the right call here. Honest read: 0.263 is near random for 4 classes, so the 0.5B model is a weak prompting baseline by design, it shows the floor, not the ceiling.

## Architecture

Diagrams in `docs/diagrams/` (source `architecture.drawio`, 9 pages): context, containers, deployment (AWS), data flow, sequence with failure path, use cases, modules, data model, state machines.

- Local: Docker Compose runs MLflow + Postgres; Feast uses sqlite; serving and the GPU fine-tune run from two venvs.
- Cloud (Terraform, `infra/aws/`): EKS with a CPU node group (MLflow, serving on an HPA) and a GPU node group scaled from zero (training and fine-tune Jobs); RDS for the MLflow backend, S3 for artifacts, ECR for images. `terraform validate` passes.

Decisions in `docs/adr/`.

## Run it

```bash
uv venv && uv pip install feast mlflow lightgbm scikit-learn pandas numpy pyarrow evidently bentoml
python scripts/gen_data.py                     # datasets in data/
docker compose up -d                           # MLflow + Postgres
# or: mlflow server --host 127.0.0.1 --port 5000 --backend-store-uri sqlite:///mlflow.db --serve-artifacts

cd feature_repo && feast apply && feast materialize-incremental "$(date -u +%Y-%m-%dT%H:%M:%S)" && cd ..
python -m pipelines.train data/reference.parquet          # train + register + promote champion
bentoml serve serving.service:ChurnScorer --port 3000     # serve
curl -XPOST localhost:3000/predict -d '{"customer_id":"c1_5"}'

python -m pipelines.drift data/current_drifted.parquet    # drift -> retrain (closed loop)
```

Fine-tune (GPU):

```bash
uv venv .venv-gpu
uv pip install --python .venv-gpu torch --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv-gpu transformers peft datasets accelerate scikit-learn mlflow
.venv-gpu/bin/python finetune/train_lora.py     # LoRA fine-tune, logs adapter to MLflow
.venv-gpu/bin/python finetune/compare.py        # fine-tune vs prompting
```

## Layout

```
feature_repo/   Feast repo (entity, feature view, one FEATURES list)
pipelines/      train.py (Prefect flow), drift.py (PSI + Evidently)
serving/        service.py (BentoML, reads champion + online features)
finetune/       train_lora.py, compare.py (PEFT LoRA vs prompting)
scripts/        gen_data.py, generate_diagrams.py
infra/aws/      EKS + RDS + S3 + ECR (Terraform)
k8s/            serving (HPA), MLflow, GPU training Job
docker/         MLflow image
docs/           adr/, diagrams/
```
