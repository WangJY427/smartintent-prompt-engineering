# Baseline vs V7: Qwen / Gemma Experimental Metrics Comparison

Datasets: Ordinary Instructions and Rule Instructions  
Metrics: IU, DI, CH, APC, OFC, LC  
Higher is better

## Ordinary Dataset

| Model | Prompt | IU | DI | CH | APC | OFC | LC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5:3b | baseline | 0.4356 | 0.4356 | 0.6040 | 0.2871 | 0.9901 | 0.9901 |
| qwen2.5:3b | v7 | 0.4158 | 0.4257 | 0.6832 | 0.2574 | 1.0000 | 1.0000 |
| gemma2:2b | baseline | 0.3663 | 0.3663 | 0.4455 | 0.3366 | 1.0000 | 1.0000 |
| gemma2:2b | v7 | 0.3861 | 0.3960 | 0.4257 | 0.3465 | 1.0000 | 1.0000 |
| gemma3:4b | baseline | 0.4455 | 0.4455 | 0.3564 | 0.4455 | 1.0000 | 1.0000 |
| gemma3:4b | v7 | 0.4950 | 0.5050 | 0.6139 | 0.3069 | 1.0000 | 1.0000 |
| gemma2:9b | baseline | 0.5050 | 0.5149 | 0.6139 | 0.4455 | 1.0000 | 1.0000 |
| gemma2:9b | v7 | 0.5644 | 0.5644 | 0.7723 | 0.4356 | 1.0000 | 1.0000 |

## Rule Dataset

| Model | Prompt | IU | DI | CH | APC | OFC | LC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5:3b | baseline | 0.0000 | 0.5185 | 0.0000 | 0.0000 | 1.0000 | 1.0000 |
| qwen2.5:3b | v7 | 0.6667 | 0.7963 | 0.8889 | 0.2963 | 0.9815 | 1.0000 |
| gemma2:2b | baseline | 0.0000 | 0.1667 | 0.0000 | 0.0000 | 1.0000 | 1.0000 |
| gemma2:2b | v7 | 0.0000 | 0.1111 | 0.0000 | 0.0000 | 1.0000 | 1.0000 |
| gemma3:4b | baseline | 0.0556 | 0.2778 | 0.0926 | 0.0000 | 1.0000 | 1.0000 |
| gemma3:4b | v7 | 0.7407 | 0.8333 | 0.9815 | 0.2407 | 1.0000 | 1.0000 |
| gemma2:9b | baseline | 0.2778 | 0.7222 | 0.4444 | 0.0000 | 1.0000 | 1.0000 |
| gemma2:9b | v7 | 0.7963 | 0.8889 | 1.0000 | 0.4444 | 1.0000 | 1.0000 |

Source: local Ollama evaluation summaries generated in this project workspace.