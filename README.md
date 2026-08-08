# AI Kubernetes Upgrade Agent

Read-only AI-powered Kubernetes upgrade **feasibility and risk assessment** tool.



> **Important:** This tool **analyzes** upgrade readiness — it does **not** perform upgrades. All kubectl operations are read-only.

## What it does

1. Collects cluster state via read-only `kubectl` commands
2. Sends cluster data + release-note context to **Ollama** (local LLM)
3. Produces a detailed report with readiness score, confidence, risk matrix, and remediation steps

## Tools required

| Tool | Purpose | Install |
|------|---------|---------|
| **Python 3.10+** | CLI runtime | [python.org](https://www.python.org/downloads/) |
| **Ollama** | Local AI (no API key, data stays on your machine) | [ollama.ai](https://ollama.ai/) |
| **kubectl** | Read-only cluster data collection | [kubernetes.io/docs/tasks/tools](https://kubernetes.io/docs/tasks/tools/) |
| **kubeconfig** | Cluster access | `~/.kube/config` or `--kubeconfig` |
| **Docker + kind** (optional) | Local test cluster | [kind.sigs.k8s.io](https://kind.sigs.k8s.io/) |

## Quick start (Ollama)

### 1. Install and start Ollama

Download from [ollama.ai](https://ollama.ai/) and pull a model:

```powershell
ollama pull llama3.1
```

Ollama runs as a background service on Windows after install. Verify:

```powershell
ollama list
curl http://localhost:11434/api/tags
```

### 2. Set up the CLI

```powershell
cd ai-kubernetes-upgrader

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env
# .env already defaults to Ollama — adjust OLLAMA_MODEL if needed
```

### 3. Run assessment

```powershell
python main.py --source 1.34 --target 1.35 -o report.md
```

## Usage

```powershell
python main.py --source 1.34 --target 1.35 -o report.md
python main.py --source 1.34 --target 1.35 --model llama3.2
python main.py --source 1.34 --target 1.35 --dry-run
python main.py --source 1.34 --target 1.35 --no-stream
```

### Recommended Ollama models

| Model | RAM needed | Notes |
|-------|------------|-------|
| `llama3.1` | ~8 GB | Default, good balance |
| `llama3.2` | ~4 GB | Smaller, faster |
| `mistral` | ~8 GB | Strong reasoning |
| `qwen2.5:14b` | ~16 GB | Better for complex clusters |

Pull any model with `ollama pull <model>`, then set `OLLAMA_MODEL=<model>` in `.env`.

### Flags

| Flag | Description |
|------|-------------|
| `--source` | Current Kubernetes version (required) |
| `--target` | Target Kubernetes version (required) |
| `-o, --output` | Report file path (default: `report.md`) |
| `--kubeconfig` | Custom kubeconfig path |
| `--model` | Ollama model name (default: `llama3.1` from `.env`) |
| `--dry-run` | Collect cluster data only |
| `--save-cluster-data` | Save raw JSON snapshot |
| `--no-stream` | Wait for full response before printing |
| `-v, --verbose` | Show collection progress |

## Test with kind (optional)

```powershell
kind create cluster --name k8s-134 --image kindest/node:v1.34.0
python main.py --source 1.34 --target 1.35 -o report.md
```

## Architecture

```
User CLI (main.py)
    │
    ├─► collector.py ──► kubectl (read-only) ──► cluster snapshot
    │
    └─► analyzer.py ──► Ollama (localhost:11434) ──► feasibility report
              │
              └── prompt.md (17-step assessment template)
```

## Troubleshooting Ollama

| Error | Fix |
|-------|-----|
| `Cannot reach Ollama` | Start Ollama app or run `ollama serve` |
| `Model not found` | Run `ollama pull llama3.1` |
| Slow / incomplete report | Use a larger model (`qwen2.5:14b`) or `--no-stream` |
| Out of memory | Switch to `llama3.2` or a smaller quant |

## Safety

- All kubectl commands are **read-only**
- Cluster data never leaves your machine (Ollama runs locally)
- Always validate AI output manually before upgrading production clusters

