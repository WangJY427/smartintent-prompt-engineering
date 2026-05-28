# Baseline vs V6: Qwen / Gemma Experimental Metrics Comparison

Datasets: Ordinary Instructions and Rule Instructions  
Metrics: IU, DI, CH, APC, OFC, LC  
Higher is better

## Ordinary Dataset

| Model | Prompt | IU | DI | CH | APC | OFC | LC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5:3b | baseline | 0.4356 | 0.4356 | 0.6040 | 0.2871 | 0.9901 | 0.9901 |
| qwen2.5:3b | v6 | 0.3861 | 0.3960 | 0.6931 | 0.2277 | 1.0000 | 1.0000 |
| gemma2:2b | baseline | 0.3663 | 0.3663 | 0.4455 | 0.3366 | 1.0000 | 1.0000 |
| gemma2:2b | v6 | 0.4257 | 0.4356 | 0.6040 | 0.3069 | 1.0000 | 1.0000 |
| gemma3:4b | baseline | 0.4455 | 0.4455 | 0.3564 | 0.4455 | 1.0000 | 1.0000 |
| gemma3:4b | v6 | 0.5149 | 0.5248 | 0.4752 | 0.3267 | 0.9604 | 1.0000 |
| gemma2:9b | baseline | 0.5050 | 0.5149 | 0.6139 | 0.4455 | 1.0000 | 1.0000 |
| gemma2:9b | v6 | 0.5347 | 0.5347 | 0.5941 | 0.4257 | 0.9901 | 1.0000 |

## Rule Dataset

| Model | Prompt | IU | DI | CH | APC | OFC | LC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5:3b | baseline | 0.0000 | 0.5185 | 0.0000 | 0.0000 | 1.0000 | 1.0000 |
| qwen2.5:3b | v6 | 0.5556 | 0.7407 | 0.8519 | 0.2593 | 0.9444 | 1.0000 |
| gemma2:2b | baseline | 0.0000 | 0.1667 | 0.0000 | 0.0000 | 1.0000 | 1.0000 |
| gemma2:2b | v6 | 0.5000 | 0.6481 | 0.8148 | 0.0741 | 1.0000 | 1.0000 |
| gemma3:4b | baseline | 0.0556 | 0.2778 | 0.0926 | 0.0000 | 1.0000 | 1.0000 |
| gemma3:4b | v6 | 0.7593 | 0.8704 | 1.0000 | 0.3333 | 1.0000 | 1.0000 |
| gemma2:9b | baseline | 0.2778 | 0.7222 | 0.4444 | 0.0000 | 1.0000 | 1.0000 |
| gemma2:9b | v6 | 0.7778 | 0.9074 | 1.0000 | 0.4444 | 1.0000 | 1.0000 |

Source: local Ollama evaluation summaries generated in this project workspace.