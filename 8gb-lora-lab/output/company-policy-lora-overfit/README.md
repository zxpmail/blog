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
- name: company-policy-lora-overfit
  results: []
---

<!-- This model card has been generated automatically according to the information the Trainer had access to. You
should probably proofread and complete it, then remove this comment. -->

# company-policy-lora-overfit

This model is a fine-tuned version of [E:/work/test4/models/Qwen3-0.6B](https://huggingface.co/E:/work/test4/models/Qwen3-0.6B) on the company_policy dataset.
It achieves the following results on the evaluation set:
- Loss: 0.0265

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
- num_epochs: 30.0

### Training results

| Training Loss | Epoch   | Step | Validation Loss |
|:-------------:|:-------:|:----:|:---------------:|
| 1.2072        | 1.3361  | 40   | 1.1230          |
| 0.1802        | 2.6723  | 80   | 0.4286          |
| 0.0765        | 4.0     | 120  | 0.1223          |
| 0.0191        | 5.3361  | 160  | 0.0697          |
| 0.0210        | 6.6723  | 200  | 0.0504          |
| 0.0081        | 8.0     | 240  | 0.0309          |
| 0.0033        | 9.3361  | 280  | 0.0415          |
| 0.0041        | 10.6723 | 320  | 0.0307          |
| 0.0011        | 12.0    | 360  | 0.0267          |
| 0.0007        | 13.3361 | 400  | 0.0266          |
| 0.0003        | 14.6723 | 440  | 0.0272          |
| 0.0003        | 16.0    | 480  | 0.0269          |
| 0.0002        | 17.3361 | 520  | 0.0266          |
| 0.0002        | 18.6723 | 560  | 0.0270          |
| 0.0002        | 20.0    | 600  | 0.0275          |
| 0.0002        | 21.3361 | 640  | 0.0266          |
| 0.0002        | 22.6723 | 680  | 0.0266          |
| 0.0002        | 24.0    | 720  | 0.0265          |
| 0.0002        | 25.3361 | 760  | 0.0274          |
| 0.0002        | 26.6723 | 800  | 0.0272          |
| 0.0002        | 28.0    | 840  | 0.0268          |
| 0.0002        | 29.3361 | 880  | 0.0270          |
| 0.0002        | 30.0    | 900  | 0.0265          |


### Framework versions

- PEFT 0.18.1
- Transformers 5.6.0
- Pytorch 2.9.1+cu128
- Datasets 4.0.0
- Tokenizers 0.22.2