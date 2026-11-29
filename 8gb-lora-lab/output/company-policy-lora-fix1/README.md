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
- name: company-policy-lora-fix1
  results: []
---

<!-- This model card has been generated automatically according to the information the Trainer had access to. You
should probably proofread and complete it, then remove this comment. -->

# company-policy-lora-fix1

This model is a fine-tuned version of [E:/work/test4/models/Qwen3-0.6B](https://huggingface.co/E:/work/test4/models/Qwen3-0.6B) on the company_policy dataset.
It achieves the following results on the evaluation set:
- Loss: 0.0355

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
| 0.5507        | 1.2927 | 40   | 0.5458          |
| 0.0807        | 2.5854 | 80   | 0.1319          |
| 0.0291        | 3.8780 | 120  | 0.0666          |
| 0.0054        | 5.1626 | 160  | 0.0364          |
| 0.0077        | 6.0    | 186  | 0.0355          |


### Framework versions

- PEFT 0.18.1
- Transformers 5.6.0
- Pytorch 2.9.1+cu128
- Datasets 4.0.0
- Tokenizers 0.22.2