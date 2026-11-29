---
library_name: peft
license: other
base_model: E:/work/test4/models/Qwen3-0.6B
tags:
- base_model:adapter:E:/work/test4/models/Qwen3-0.6B
- llama-factory
- lora
- transformers
pipeline_tag: text-generation
model-index:
- name: company-policy-lora-v3-repro
  results: []
---

<!-- This model card has been generated automatically according to the information the Trainer had access to. You
should probably proofread and complete it, then remove this comment. -->

# company-policy-lora-v3-repro

This model is a fine-tuned version of [E:/work/test4/models/Qwen3-0.6B](https://huggingface.co/E:/work/test4/models/Qwen3-0.6B) on the company_policy_v3 dataset.
It achieves the following results on the evaluation set:
- Loss: 0.0293

## Model description

More information needed

## Intended uses & limitations

More information needed

## Training and evaluation data

More information needed

## Training procedure

### Training hyperparameters

The following hyperparameters were used during training:
- learning_rate: 0.0001
- train_batch_size: 2
- eval_batch_size: 1
- seed: 42
- gradient_accumulation_steps: 4
- total_train_batch_size: 8
- optimizer: Use OptimizerNames.ADAMW_TORCH_FUSED with betas=(0.9,0.999) and epsilon=1e-08 and optimizer_args=No additional optimizer arguments
- lr_scheduler_type: cosine
- lr_scheduler_warmup_steps: 0.1
- num_epochs: 6.0

### Training results

| Training Loss | Epoch  | Step | Validation Loss |
|:-------------:|:------:|:----:|:---------------:|
| 0.4206        | 1.5437 | 40   | 0.3463          |
| 0.0797        | 3.0777 | 80   | 0.0734          |
| 0.0123        | 4.6214 | 120  | 0.0325          |
| 0.0078        | 6.0    | 156  | 0.0293          |


### Framework versions

- PEFT 0.18.1
- Transformers 5.6.0
- Pytorch 2.9.1+cu128
- Datasets 4.0.0
- Tokenizers 0.22.2