<!-- provider=heuristic fast=gemini-3.5-flash-lite reasoning=gemini-3-flash-preview samples=200 -->
# VN-ContractGuard — 200-Sample Ablation Evaluation Report

## 1. Classification & Trap Robustness

| Mode | ILLEGAL P | ILLEGAL R | ILLEGAL F1 | Macro-F1 | SAFE FPR | Tricky SAFE Trap FPR | Colloquial Illegal R | Severity Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `zero_shot` | 75.0% | 8.6% | 15.4% | 38.8% | 2.5% | 6.7% | 7.1% | 46.5% |
| `simple_rag` | 75.0% | 8.6% | 15.4% | 39.7% | 2.5% | 6.7% | 7.1% | 46.5% |
| `agentic_rag` | 85.7% | 17.1% | 28.6% | 44.6% | 2.5% | 6.7% | 21.4% | 49.5% |
| `full` | 92.9% | 55.7% | 69.6% | 60.7% | 3.8% | 6.7% | 32.1% | 61.5% |

## 2. Citation Grounding, Self-Correction & System Efficiency

| Mode | Citation P | Citation R | Citation Exact Match | Self-Correction Rate | Self-Correction Gain (vs Simple RAG) | Avg Latency (ms/sample) | MCP Tool Success Rate |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `zero_shot` | 0.0% | 0.0% | 0.0% | 0.0% | N/A | 0.1 | N/A |
| `simple_rag` | 50.0% | 6.9% | 4.3% | 0.0% | N/A | 1.9 | 100.0% |
| `agentic_rag` | 42.3% | 15.1% | 1.4% | 34.5% | +4.9% | 4.5 | 100.0% |
| `full` | 76.1% | 47.9% | 45.7% | 34.5% | +21.0% | 4.4 | 100.0% |
