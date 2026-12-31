
import json
import re
import shutil
import subprocess

from .base import MonitoringAdapter


class KubernetesMonitor(MonitoringAdapter):

    def _run_kubectl(self, command):
        if not shutil.which("kubectl"):
            raise RuntimeError("kubectl CLI is not available.")

        try:
            result = subprocess.run(
                ["kubectl"] + command,
                capture_output=True,
                text=True,
                check=True,
                timeout=30
            )
            return result.stdout.strip()

        except subprocess.CalledProcessError as error:
            raise RuntimeError(
                error.stderr.strip() or "kubectl command failed."
            )

        except subprocess.TimeoutExpired:
            raise RuntimeError("kubectl command timed out.")

    def _find_pod(self, name_or_label):
        if not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9_.-]*",
            name_or_label
        ):
            raise RuntimeError(
                "Invalid Kubernetes pod name or application label."
            )

        # First try an exact pod name.
        try:
            output = self._run_kubectl([
                "get", "pod", name_or_label, "-o", "json"
            ])
            return json.loads(output)

        except RuntimeError:
            pass

        # Otherwise, find a pod using the application's app label.
        output = self._run_kubectl([
            "get", "pods",
            "-l", f"app={name_or_label}",
            "-o", "json"
        ])

        result = json.loads(output)
        items = result.get("items", [])

        if not items:
            raise RuntimeError(
                f"No Kubernetes pod found for '{name_or_label}'."
            )

        return items[0]

    # Get raw network traffic counters from the Kubernetes pod.
    def _get_network_counters(self, pod_name: str) -> dict:
        received = self._run_kubectl([
            "exec", pod_name,
            "--", "cat",
            "/sys/class/net/eth0/statistics/rx_bytes"
        ])

        transmitted = self._run_kubectl([
            "exec", pod_name,
            "--", "cat",
            "/sys/class/net/eth0/statistics/tx_bytes"
        ])

        return {
            "network_received_bytes": int(received),
            "network_transmitted_bytes": int(transmitted)
        }

    def collect_metrics(self, container_name: str) -> dict:
        pod = self._find_pod(container_name)
        pod_name = pod["metadata"]["name"]

        # Collect raw network counters.
        network_counters = self._get_network_counters(pod_name)

        output = self._run_kubectl([
            "top", "pod", pod_name, "--no-headers"
        ])

        parts = output.split()

        if len(parts) < 3:
            raise RuntimeError(
                "Unexpected Kubernetes metrics response."
            )

        return {
            "provider": "kubernetes",
            "pod_name": pod_name,
            "pod_ip": pod.get("status", {}).get("podIP"),
            "node_name": pod.get("spec", {}).get("nodeName"),
            "cpu_usage": parts[1],
            "memory_usage": parts[2],
            "cpu_unit": "millicores",
            "memory_unit": "Mi",
            "metrics_source": "Kubernetes Metrics Server",

            # Network traffic counters in bytes.
            "network_received_bytes":
                network_counters["network_received_bytes"],
            "network_transmitted_bytes":
                network_counters["network_transmitted_bytes"]
        }

    def check_health(self, container_name: str) -> dict:
        pod = self._find_pod(container_name)

        metadata = pod.get("metadata", {})
        status = pod.get("status", {})
        phase = status.get("phase", "Unknown")

        container_statuses = status.get("containerStatuses", [])

        ready_count = sum(
            1 for item in container_statuses if item.get("ready")
        )

        total_count = len(container_statuses)

        return {
            "provider": "kubernetes",
            "pod_name": metadata.get("name"),
            "namespace": metadata.get("namespace"),
            "status": phase,
            "running": phase == "Running",
            "ready_containers": ready_count,
            "total_containers": total_count,
            "pod_ip": status.get("podIP"),
            "node_name": pod.get("spec", {}).get("nodeName"),
            "restart_count": sum(
                item.get("restartCount", 0)
                for item in container_statuses
            )
        }
