"""Read-only Kubernetes cluster data collector."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


# Every kubectl invocation is read-only (get, describe, version, top, api-resources).
KUBECTL_COMMANDS: list[tuple[str, list[str]]] = [
    ("version", ["kubectl", "version", "-o", "json"]),
    ("cluster_info", ["kubectl", "cluster-info"]),
    ("nodes", ["kubectl", "get", "nodes", "-o", "wide"]),
    ("namespaces", ["kubectl", "get", "ns"]),
    ("api_resources", ["kubectl", "api-resources"]),
    ("api_services", ["kubectl", "get", "apiservices"]),
    ("all_resources", ["kubectl", "get", "all", "-A"]),
    ("deployments", ["kubectl", "get", "deploy", "-A", "-o", "wide"]),
    ("statefulsets", ["kubectl", "get", "sts", "-A", "-o", "wide"]),
    ("daemonsets", ["kubectl", "get", "ds", "-A", "-o", "wide"]),
    ("jobs", ["kubectl", "get", "jobs", "-A"]),
    ("cronjobs", ["kubectl", "get", "cronjobs", "-A"]),
    ("crds", ["kubectl", "get", "crd"]),
    ("crd_yaml", ["kubectl", "get", "crd", "-o", "yaml"]),
    ("validating_webhooks", ["kubectl", "get", "validatingwebhookconfigurations"]),
    ("mutating_webhooks", ["kubectl", "get", "mutatingwebhookconfigurations"]),
    ("storageclasses", ["kubectl", "get", "storageclass"]),
    ("pvcs", ["kubectl", "get", "pvc", "-A"]),
    ("pvs", ["kubectl", "get", "pv"]),
    ("ingress", ["kubectl", "get", "ingress", "-A"]),
    ("networkpolicies", ["kubectl", "get", "networkpolicies", "-A"]),
    ("nodes_yaml", ["kubectl", "get", "nodes", "-o", "yaml"]),
    ("top_nodes", ["kubectl", "top", "nodes"]),
    ("top_pods", ["kubectl", "top", "pods", "-A"]),
]


@dataclass
class ClusterSnapshot:
    """Collected cluster state from read-only kubectl commands."""

    source_version: str
    commands: dict[str, str] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)

    def to_context(self) -> str:
        sections: list[str] = [
            f"# Cluster Snapshot (source version: {self.source_version})",
            "",
            "All data below was collected via read-only kubectl commands.",
            "",
        ]
        for name, output in self.commands.items():
            sections.append(f"## {name}")
            sections.append("```")
            sections.append(output.strip() or "(empty)")
            sections.append("```")
            sections.append("")

        if self.errors:
            sections.append("## Collection Warnings")
            for name, err in self.errors.items():
                sections.append(f"- **{name}**: {err}")
            sections.append("")

        return "\n".join(sections)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {
            "source_version": self.source_version,
            "commands": self.commands,
            "errors": self.errors,
        }
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _run_kubectl(cmd: list[str], kubeconfig: str | None) -> tuple[str, str | None]:
    env_cmd = list(cmd)
    if kubeconfig:
        env_cmd = cmd[:1] + ["--kubeconfig", kubeconfig] + cmd[1:]

    try:
        result = subprocess.run(
            env_cmd,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except FileNotFoundError:
        return "", "kubectl not found — install kubectl and ensure it is on PATH"
    except subprocess.TimeoutExpired:
        return "", f"command timed out: {' '.join(env_cmd)}"

    if result.returncode != 0:
        stderr = (result.stderr or result.stdout or "unknown error").strip()
        return result.stdout or "", stderr

    return result.stdout, None


def collect_cluster_data(
    source_version: str,
    kubeconfig: str | None = None,
    *,
    verbose: bool = False,
) -> ClusterSnapshot:
    snapshot = ClusterSnapshot(source_version=source_version)

    for name, cmd in KUBECTL_COMMANDS:
        if verbose:
            print(f"  Collecting: {name}...")
        output, err = _run_kubectl(cmd, kubeconfig)
        snapshot.commands[name] = output
        if err:
            snapshot.errors[name] = err

    return snapshot
