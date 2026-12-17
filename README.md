# MLOps platform: train, serve, monitor, retrain

Showcase project. A churn model that trains, serves, watches itself for drift and retrains, plus a LoRA fine-tune measured against prompting. The loop is closed: a drifted batch triggers a retrain, and only a model that beats the current champion reaches production.

- **Feature store (Feast):** one feature list feeds training and serving; offline point-in-time joins, online lookup by `customer_id`.
- **Training (Prefect + LightGBM):** point-in-time training frame, logged and registered in MLflow.
- **Registry gate (MLflow):** a version becomes `champion` only if its AUC beats the current one; serving loads `@champion`.
- **Serving (BentoML):** `customer_id` in, churn probability + decision + model version out.
- **Drift to retrain (PSI + Evidently):** enough drift retrains on combined data, still through the gate.
- **Fine-tune vs prompting (PEFT LoRA):** DistilBERT LoRA vs zero-shot prompting on the same eval set.

![Champion vs drift retrain in MLflow](docs/screenshots/02-mlflow-champion-vs-retrain.png)

## Results

| What | Result |
|---|---|
| Champion churn model (8,000 rows, churn rate 0.24) | AUC **0.740**, accuracy **0.762**, F1 **0.404** |
| Clean production batch | drift share **0.00**, no retrain |
| Drifted batch | drift share **0.50** (PSI: monthly_charge 0.66, support_tickets 1.05, payment_failures 0.65), retrain fired |
| Drift retrain (12,000 rows) | AUC 0.7397 vs champion 0.7400: **not promoted**, champion stayed live |
| Serving | `c1_5` scored **0.5145** by v2; unknown customer returns an error body, no crash |
| LoRA fine-tune (AG News, 4 classes) | **0.908** accuracy, **5.6 ms**/example, 1.31% of params trained (888,580), 107 s on one GPU |
| Zero-shot prompting, Qwen2.5-0.5B, same 400 examples | **0.263** accuracy (near random for 4 classes), **79.4 ms**/example |
| Tests | 5 unit tests pass, ruff clean, Terraform validates |

## What testing found

1. **Serving returned 1.0 for everyone.** `mlflow.pyfunc` on a LightGBM classifier returns the class, not the probability. Serving now loads the native model and uses `predict_proba`: `c1_5` went from 1.0 to 0.5145.
2. **The drift retrain did not deserve promotion.** Trained on drifted plus reference data it matched AUC (0.7397 vs 0.7400) but dropped accuracy 0.762 to 0.688 and F1 0.404 to 0.264. The gate kept v2, which is the point of the gate.
3. **Two drift tests disagree.** Evidently's Wasserstein test flags 5 of 6 columns on the drifted batch; PSI over 0.2 flags 3. The retrain decision uses PSI so it is explainable per feature and does not move with Evidently's API; the Evidently report stays for operators.
4. **MLflow in Docker was OOM-killed (exit 137) and refused host traffic.** MLflow 3.18's security middleware allows localhost only. The lab runs the MLflow server from the venv; the cloud version runs it in the cluster behind a service.
5. **MLflow crashed at the end of a run on Windows.** It prints an emoji that the cp1252 console cannot encode, after the model is registered. Runs now set `PYTHONUTF8=1`.
6. **Feast resolved paths from the repo folder, not the project.** The FileSource pointed at `feature_repo/data/`; it now points at `../data/reference.parquet`.

## How it works

1. `scripts/gen_data.py` writes a reference set and two production batches (clean, drifted).
2. `feast apply` + `materialize` load features offline and online.
3. `pipelines.train` builds a point-in-time frame, trains LightGBM, logs, registers, promotes only on a better AUC.
4. `serving.service` loads `models:/churn-model@champion` and reads online features per request.
5. `pipelines.drift` computes PSI per feature, writes an Evidently report, retrains on combined data when more than 40% of features drift.
6. `finetune/train_lora.py` and `finetune/compare.py` run the fine-tune and the prompting baseline on the GPU and log both to MLflow.

## Screenshots

<!-- gallery:screenshots:start -->
6 screenshots from local runs (showcase, not client data).

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/01-mlflow-registry-champion.png"><img src="docs/screenshots/01-mlflow-registry-champion.png" alt="MLflow registry: v2 holds the champion alias; v3 (drift retrain) was registered but not promoted"></a><br><sub>MLflow registry: v2 holds the champion alias; v3 (drift retrain) was registered but not promoted</sub></td><td width="50%" valign="top"><a href="docs/screenshots/02-mlflow-champion-vs-retrain.png"><img src="docs/screenshots/02-mlflow-champion-vs-retrain.png" alt="Champion vs drift retrain: 8,000 vs 12,000 rows, accuracy 0.762 vs 0.688, F1 0.404 vs 0.264, so the gate kept v2"></a><br><sub>Champion vs drift retrain: 8,000 vs 12,000 rows, accuracy 0.762 vs 0.688, F1 0.404 vs 0.264, so the gate kept v2</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/03-evidently-drift-report.png"><img src="docs/screenshots/03-evidently-drift-report.png" alt="Evidently report on the drifted batch: Wasserstein flags 5 of 6 columns; the retrain gate uses PSI (3 of 6 over 0.2)"></a><br><sub>Evidently report on the drifted batch: Wasserstein flags 5 of 6 columns; the retrain gate uses PSI (3 of 6 over 0.2)</sub></td><td width="50%" valign="top"><a href="docs/screenshots/04-mlflow-lora-run.png"><img src="docs/screenshots/04-mlflow-lora-run.png" alt="LoRA fine-tune run: 0.901 accuracy, 888,580 trainable params (1.31%), 107.5 s on one GPU"></a><br><sub>LoRA fine-tune run: 0.901 accuracy, 888,580 trainable params (1.31%), 107.5 s on one GPU</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/05-mlflow-finetune-vs-prompting.png"><img src="docs/screenshots/05-mlflow-finetune-vs-prompting.png" alt="Same 400 examples: fine-tune 0.9075 at 5.6 ms vs zero-shot prompting 0.2625 at 79.4 ms"></a><br><sub>Same 400 examples: fine-tune 0.9075 at 5.6 ms vs zero-shot prompting 0.2625 at 79.4 ms</sub></td><td width="50%" valign="top"><a href="docs/screenshots/06-bentoml-predict.png"><img src="docs/screenshots/06-bentoml-predict.png" alt="BentoML /predict: customer c1_5 scored 0.5145 by champion v2 from Feast online features"></a><br><sub>BentoML /predict: customer c1_5 scored 0.5145 by champion v2 from Feast online features</sub></td></tr>
</table>
<!-- gallery:screenshots:end -->

## Architecture

<!-- gallery:architecture:start -->
Nine draw.io diagrams; source in `docs/diagrams/architecture.drawio`. Click for full size.

<table>
<tr><td width="33%" valign="top"><a href="docs/diagrams/1-context.png"><img src="docs/diagrams/1-context.png" alt="1. System context"></a><br><sub>1. System context</sub></td><td width="33%" valign="top"><a href="docs/diagrams/2-containers.png"><img src="docs/diagrams/2-containers.png" alt="2. Containers"></a><br><sub>2. Containers</sub></td><td width="33%" valign="top"><a href="docs/diagrams/3-deployment.png"><img src="docs/diagrams/3-deployment.png" alt="3. Deployment (AWS)"></a><br><sub>3. Deployment (AWS)</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/4-data-flow.png"><img src="docs/diagrams/4-data-flow.png" alt="4. Data flow"></a><br><sub>4. Data flow</sub></td><td width="33%" valign="top"><a href="docs/diagrams/5-sequence.png"><img src="docs/diagrams/5-sequence.png" alt="5. Sequence: score a customer"></a><br><sub>5. Sequence: score a customer</sub></td><td width="33%" valign="top"><a href="docs/diagrams/6-use-cases.png"><img src="docs/diagrams/6-use-cases.png" alt="6. Use cases"></a><br><sub>6. Use cases</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/7-modules.png"><img src="docs/diagrams/7-modules.png" alt="7. Modules"></a><br><sub>7. Modules</sub></td><td width="33%" valign="top"><a href="docs/diagrams/8-data-model.png"><img src="docs/diagrams/8-data-model.png" alt="8. Data model"></a><br><sub>8. Data model</sub></td><td width="33%" valign="top"><a href="docs/diagrams/9-state-machines.png"><img src="docs/diagrams/9-state-machines.png" alt="9. State machines"></a><br><sub>9. State machines</sub></td></tr>
</table>
<!-- gallery:architecture:end -->

## Run it

```bash
uv venv && uv pip install feast mlflow lightgbm scikit-learn pandas numpy pyarrow evidently bentoml
python scripts/gen_data.py
mlflow server --host 127.0.0.1 --port 5000 --backend-store-uri sqlite:///mlflow.db --serve-artifacts

cd feature_repo && feast apply && feast materialize-incremental "$(date -u +%Y-%m-%dT%H:%M:%S)" && cd ..
python -m pipelines.train data/reference.parquet
bentoml serve serving.service:ChurnScorer --port 3000
curl -XPOST localhost:3000/predict -d '{"customer_id":"c1_5"}'
python -m pipelines.drift data/current_drifted.parquet
```

Fine-tune (CUDA GPU):

```bash
uv venv .venv-gpu
uv pip install --python .venv-gpu torch --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv-gpu transformers peft datasets accelerate scikit-learn mlflow
.venv-gpu/bin/python finetune/train_lora.py
.venv-gpu/bin/python finetune/compare.py
```

## Cloud version

`infra/aws` (Terraform, validates): EKS with a CPU node group for MLflow and serving (HPA 2 to 10) and a GPU node group scaled from zero for training and fine-tune Jobs; RDS Postgres for the MLflow backend, S3 for artifacts, ECR for images. `k8s/` holds the serving, MLflow and GPU Job manifests. About USD 340/month on-demand list prices in eu-west-1 at 10 GPU hours a month (EKS 73, 2x m6i.large 156, RDS 59, NAT 35, GPU 11, S3 and ECR 5); not deployed.

## Decisions

<!-- gallery:decisions:start -->
- [ADR 0001: Feast for the feature store](docs/adr/0001-feast-feature-store.md)
- [ADR 0002: MLflow registry with a champion alias](docs/adr/0002-mlflow-registry-champion.md)
- [ADR 0003: Prefect for pipeline orchestration](docs/adr/0003-prefect-orchestration.md)
- [ADR 0004: PSI drift detection drives retraining](docs/adr/0004-drift-psi-retrain.md)
- [ADR 0005: LoRA fine-tuning for the narrow text task](docs/adr/0005-lora-vs-prompting.md)
- [ADR 0006: EKS with a GPU node group scaled from zero](docs/adr/0006-eks-gpu-from-zero.md)
<!-- gallery:decisions:end -->

## Limits

- Churn data is synthetic (generator with a drift knob); a real dataset replaces `gen_data.py`.
- The prompting baseline is a 0.5B model, so it shows the floor, not what a frontier model would score.
- Feast online store is sqlite and MLflow artifacts are local in the lab; Redis and S3 in the cloud.
- CI is committed but not run (GitHub Actions billing).
