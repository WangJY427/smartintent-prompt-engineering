# Baseline vs V7.2: Qwen / Gemma Experimental Metrics Comparison

Datasets: Ordinary Instructions and Rule Instructions  
Metrics: IU, DI, CH, APC, OFC, LC  
Higher is better

## Ordinary Dataset

| Model | Prompt | IU | DI | CH | APC | OFC | LC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5:3b | baseline | 0.4356 | 0.4356 | 0.6040 | 0.2871 | 0.9901 | 0.9901 |
| qwen2.5:3b | v7.2 | 0.4851 | 0.4950 | 0.7327 | 0.4158 | 1.0000 | 1.0000 |
| gemma2:2b | baseline | 0.3663 | 0.3663 | 0.4455 | 0.3366 | 1.0000 | 1.0000 |
| gemma2:2b | v7.2 | 0.3762 | 0.3762 | 0.3762 | 0.2871 | 1.0000 | 1.0000 |
| gemma3:4b | baseline | 0.4455 | 0.4455 | 0.3564 | 0.4455 | 1.0000 | 1.0000 |
| gemma3:4b | v7.2 | 0.5248 | 0.5248 | 0.5545 | 0.3861 | 0.9901 | 1.0000 |
| gemma2:9b | baseline | 0.5050 | 0.5149 | 0.6139 | 0.4455 | 1.0000 | 1.0000 |
| gemma2:9b | v7.2 | 0.5941 | 0.5941 | 0.6832 | 0.4950 | 1.0000 | 1.0000 |

## Rule Dataset

| Model | Prompt | IU | DI | CH | APC | OFC | LC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5:3b | baseline | 0.0000 | 0.5185 | 0.0000 | 0.0000 | 1.0000 | 1.0000 |
| qwen2.5:3b | v7.2 | 0.6852 | 0.8519 | 0.9074 | 0.2407 | 1.0000 | 1.0000 |
| gemma2:2b | baseline | 0.0000 | 0.1667 | 0.0000 | 0.0000 | 1.0000 | 1.0000 |
| gemma2:2b | v7.2 | 0.6296 | 0.7222 | 0.9259 | 0.1111 | 0.9444 | 1.0000 |
| gemma3:4b | baseline | 0.0556 | 0.2778 | 0.0926 | 0.0000 | 1.0000 | 1.0000 |
| gemma3:4b | v7.2 | 0.7407 | 0.8889 | 1.0000 | 0.2222 | 1.0000 | 1.0000 |
| gemma2:9b | baseline | 0.2778 | 0.7222 | 0.4444 | 0.0000 | 1.0000 | 1.0000 |
| gemma2:9b | v7.2 | 0.8148 | 0.9259 | 1.0000 | 0.4259 | 1.0000 | 1.0000 |

Source: local Ollama evaluation summaries generated in this project workspace.
