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
- name: company-policy-lora-overfit-ckpt
  results: []
---

<!-- This model card has been generated automatically according to the information the Trainer had access to. You
should probably proofread and complete it, then remove this comment. -->

# company-policy-lora-overfit-ckpt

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

| Training Loss | Epoch | Step | Validation Loss |
|:-------------:|:-----:|:----:|:---------------:|
| 1.6830        | 1.0   | 30   | 1.5326          |
| 0.5088        | 2.0   | 60   | 0.6345          |
| 0.1678        | 3.0   | 90   | 0.2294          |
| 0.0765        | 4.0   | 120  | 0.1223          |
| 0.0429        | 5.0   | 150  | 0.0777          |
| 0.0178        | 6.0   | 180  | 0.0419          |
| 0.0154        | 7.0   | 210  | 0.0519          |
| 0.0081        | 8.0   | 240  | 0.0309          |
| 0.0043        | 9.0   | 270  | 0.0505          |
| 0.0204        | 10.0  | 300  | 0.0475          |
| 0.0019        | 11.0  | 330  | 0.0294          |
| 0.0011        | 12.0  | 360  | 0.0267          |
| 0.0006        | 13.0  | 390  | 0.0284          |
| 0.0004        | 14.0  | 420  | 0.0280          |
| 0.0003        | 15.0  | 450  | 0.0271          |
| 0.0003        | 16.0  | 480  | 0.0269          |
| 0.0002        | 17.0  | 510  | 0.0268          |
| 0.0002        | 18.0  | 540  | 0.0268          |
| 0.0002        | 19.0  | 570  | 0.0265          |
| 0.0002        | 20.0  | 600  | 0.0275          |
| 0.0002        | 21.0  | 630  | 0.0265          |
| 0.0002        | 22.0  | 660  | 0.0266          |
| 0.0002        | 23.0  | 690  | 0.0272          |
| 0.0002        | 24.0  | 720  | 0.0265          |
| 0.0002        | 25.0  | 750  | 0.0275          |
| 0.0002        | 26.0  | 780  | 0.0268          |
| 0.0002        | 27.0  | 810  | 0.0267          |
| 0.0002        | 28.0  | 840  | 0.0268          |
| 0.0002        | 29.0  | 870  | 0.0271          |
| 0.0002        | 30.0  | 900  | 0.0265          |


### Framework versions

- PEFT 0.18.1
- Transformers 5.6.0
- Pytorch 2.9.1+cu128
- Datasets 4.0.0
- Tokenizers 0.22.2