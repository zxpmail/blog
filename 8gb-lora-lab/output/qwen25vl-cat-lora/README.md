---
library_name: peft
license: other
base_model: E:/work/test4/models/Qwen2.5-VL-3B-Instruct
tags:
- base_model:adapter:E:/work/test4/models/Qwen2.5-VL-3B-Instruct
- llama-factory
- lora
- transformers
pipeline_tag: text-generation
model-index:
- name: qwen25vl-cat-lora
  results: []
---

<!-- This model card has been generated automatically according to the information the Trainer had access to. You
should probably proofread and complete it, then remove this comment. -->

# qwen25vl-cat-lora

This model is a fine-tuned version of [E:/work/test4/models/Qwen2.5-VL-3B-Instruct](https://huggingface.co/E:/work/test4/models/Qwen2.5-VL-3B-Instruct) on the cat_breed_20 dataset.
It achieves the following results on the evaluation set:
- Loss: 0.0001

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
- train_batch_size: 1
- eval_batch_size: 1
- seed: 42
- gradient_accumulation_steps: 8
- total_train_batch_size: 8
- optimizer: Use OptimizerNames.ADAMW_TORCH_FUSED with betas=(0.9,0.999) and epsilon=1e-08 and optimizer_args=No additional optimizer arguments
- lr_scheduler_type: cosine
- lr_scheduler_warmup_steps: 0.1
- num_epochs: 12.0

### Training results

| Training Loss | Epoch  | Step | Validation Loss |
|:-------------:|:------:|:----:|:---------------:|
| 0.0290        | 2.5246 | 20   | 0.0117          |
| 0.0002        | 5.0    | 40   | 0.0002          |
| 0.0001        | 7.5246 | 60   | 0.0001          |
| 0.0001        | 10.0   | 80   | 0.0001          |
| 0.0001        | 12.0   | 96   | 0.0001          |


### Framework versions

- PEFT 0.18.1
- Transformers 5.6.0
- Pytorch 2.9.1+cu128
- Datasets 4.0.0
- Tokenizers 0.22.2