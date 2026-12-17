# ADR 0006: EKS with a GPU node group scaled from zero

## Status
Accepted

## Context
Serving and MLflow run continuously on CPU; training and LoRA fine-tuning need a GPU but only while a job runs. Paying for an idle GPU node is waste.

## Decision
One EKS cluster, two managed node groups: CPU (m6i.large, 2-6) for MLflow and serving (HPA 2-10), and GPU (g5.xlarge, min 0 max 4) tainted `nvidia.com/gpu`. Training/fine-tuning run as Jobs that tolerate the taint; the node group scales up for the Job and back to zero after.

## Consequences
- No standing GPU cost; the GPU appears only for a training or fine-tune Job.
- MLflow backend on RDS, artifacts on S3, images on ECR.
- Local dev uses Docker Compose (MLflow + Postgres) and the GPU venv directly, same code.
