<!-- provider=gemini fast=gemini-3.5-flash-lite reasoning=gemini-3-flash-preview samples=6 -->
# VN-ContractGuard — 200-Sample Ablation Evaluation Report

## 1. Classification & Trap Robustness

| Mode | ILLEGAL P | ILLEGAL R | ILLEGAL F1 | Macro-F1 | SAFE FPR | Tricky SAFE Trap FPR | Colloquial Illegal R | Severity Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `zero_shot` | 50.0% | 100.0% | 66.7% | 48.9% | 33.3% | 100.0% | 100.0% | 83.3% |
| `simple_rag` | 50.0% | 100.0% | 66.7% | 48.9% | 33.3% | 100.0% | 100.0% | 83.3% |
| `agentic_rag` | 50.0% | 100.0% | 66.7% | 38.9% | 66.7% | 100.0% | 100.0% | 66.7% |
| `full` | 50.0% | 100.0% | 66.7% | 48.9% | 33.3% | 0.0% | 100.0% | 83.3% |

## 2. Citation Grounding, Self-Correction & System Efficiency

| Mode | Citation P | Citation R | Citation Exact Match | Self-Correction Rate | Self-Correction Gain (vs Simple RAG) | Avg Latency (ms/sample) | MCP Tool Success Rate |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `zero_shot` | 0.0% | 0.0% | 0.0% | 0.0% | N/A | 3805.3 | N/A |
| `simple_rag` | 16.7% | 50.0% | 50.0% | 0.0% | N/A | 8613.8 | 100.0% |
| `agentic_rag` | 10.0% | 50.0% | 0.0% | 50.0% | -10.0% | 6636.1 | 100.0% |
| `full` | 11.1% | 50.0% | 50.0% | 50.0% | +0.0% | 30349.5 | 100.0% |
