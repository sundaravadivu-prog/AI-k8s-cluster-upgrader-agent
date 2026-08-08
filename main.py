#!/usr/bin/env python3
"""AI Kubernetes Upgrade Feasibility Agent — read-only cluster assessment CLI."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from analyzer import UpgradeAnalyzer
from collector import collect_cluster_data

console = Console()
load_dotenv()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "AI-powered Kubernetes upgrade feasibility assessment. "
            "Collects read-only cluster data and generates a risk report."
        ),
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Current Kubernetes version (e.g. 1.34)",
    )
    parser.add_argument(
        "--target",
        required=True,
        help="Target Kubernetes version (e.g. 1.35)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="report.md",
        help="Output report path (default: report.md)",
    )
    parser.add_argument(
        "--kubeconfig",
        default=os.getenv("KUBECONFIG"),
        help="Path to kubeconfig (default: ~/.kube/config)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Ollama model name (default: from .env or llama3.1)",
    )
    parser.add_argument(
        "--save-cluster-data",
        metavar="PATH",
        help="Save raw cluster snapshot JSON to this path",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Collect cluster data only; skip AI analysis",
    )
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="Wait for full AI response before printing",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Verbose collection output",
    )
    return parser.parse_args()


def _report_header(source: str, target: str, model: str) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""# Kubernetes Upgrade Feasibility Assessment

| Field | Value |
|-------|-------|
| Source Version | {source} |
| Target Version | {target} |
| AI Provider | Ollama |
| Model | {model} |
| Generated | {ts} |

---

"""


def _stream_ollama(response, report_parts: list[str]) -> None:
    console.print(
        Panel(
            "[bold cyan]Streaming upgrade assessment (Ollama)...[/bold cyan]",
            title="AI Analysis",
        )
    )
    for delta in response:
        console.print(delta, end="")
        report_parts.append(delta)
    console.print()


def main() -> int:
    args = parse_args()

    console.print(
        Panel.fit(
            "[bold]AI Kubernetes Upgrade Agent[/bold]\n"
            "[dim]Read-only feasibility assessment — never mutates your cluster[/dim]",
            border_style="blue",
        )
    )

    console.print(f"\n[bold]Step 1/2[/bold] Collecting cluster data ({args.source} → {args.target})...")
    snapshot = collect_cluster_data(
        args.source,
        kubeconfig=args.kubeconfig,
        verbose=args.verbose,
    )

    if snapshot.errors:
        console.print(
            f"[yellow]Warning:[/yellow] {len(snapshot.errors)} kubectl command(s) had issues "
            "(metrics-server missing, etc.). Analysis continues with available data."
        )

    if args.save_cluster_data:
        out = Path(args.save_cluster_data)
        snapshot.save(out)
        console.print(f"[green]Cluster snapshot saved:[/green] {out}")

    if args.dry_run:
        console.print("[green]Dry run complete.[/green] Cluster data collected; AI analysis skipped.")
        console.print(snapshot.to_context()[:2000] + "\n... (truncated)")
        return 0

    model = args.model or os.getenv("OLLAMA_MODEL", "llama3.1")

    console.print(f"\n[bold]Step 2/2[/bold] Running Ollama assessment ({model})...")
    try:
        analyzer = UpgradeAnalyzer(model=model)
    except ValueError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        return 1

    cluster_context = snapshot.to_context()
    report_parts: list[str] = [_report_header(args.source, args.target, model)]

    try:
        result = analyzer.analyze(
            cluster_context,
            args.source,
            args.target,
            stream=not args.no_stream,
        )
    except Exception as exc:
        console.print(f"[red]AI analysis failed:[/red] {exc}")
        return 1

    if args.no_stream:
        content = result if isinstance(result, str) else ""
        report_parts.append(content)
        console.print(Markdown(content))
    else:
        _stream_ollama(result, report_parts)

    report_text = "".join(report_parts)
    output_path = Path(args.output)
    output_path.write_text(report_text, encoding="utf-8")
    console.print(f"\n[green]Report saved:[/green] {output_path.resolve()}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
