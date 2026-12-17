# ADR 0005: LoRA fine-tuning for the narrow text task

## Status
Accepted

## Context
A high-volume, narrow classification task (news topic, 4 classes) can be served two ways: fine-tune a small model, or prompt an LLM per request. The choice drives accuracy, latency and cost.

## Decision
Fine-tune DistilBERT with LoRA (PEFT): train only the adapters (1.31% of parameters), log the adapter to MLflow. Keep a prompting baseline (zero-shot Qwen2.5-0.5B-Instruct) measured on the same eval set.

## Consequences
- Measured: fine-tune 90.75% accuracy at 5.6 ms/example; zero-shot 0.5B prompting 26.25% (near random for 4 classes) at 79.4 ms/example.
- For this task shape, a tiny fine-tuned model wins on accuracy, latency and cost. A frontier model prompted would likely raise accuracy but at far higher per-call latency and cost; the fine-tune is the right call for high volume and a fixed label set.
- LoRA keeps the training artifact tiny (~3.5 MB adapter) and the base model frozen.
