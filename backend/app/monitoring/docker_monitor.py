
import json
import shutil
import subprocess

from .base import MonitoringAdapter


class DockerMonitor(MonitoringAdapter):

    def _run_docker(self, command):
        if not shutil.which("docker"):
            raise RuntimeError("Docker CLI is not available.")

        try:
            result = subprocess.run(
                ["docker"] + command,
                capture_output=True,
                text=True,
                check=True,
                timeout=30
            )
            return result.stdout.strip()

        except subprocess.CalledProcessError as error:
            raise RuntimeError(
                error.stderr.strip() or "Docker command failed."
            )

        except subprocess.TimeoutExpired:
            raise RuntimeError("Docker command timed out.")

    # --------------------------------------------------
    # NETWORK COUNTERS
    # --------------------------------------------------

    def _get_network_counters(self, container_name: str) -> dict:
        """Collect raw network bytes received and transmitted."""

        received = self._run_docker([
            "exec",
            container_name,
            "cat",
            "/sys/class/net/eth0/statistics/rx_bytes"
        ])

        transmitted = self._run_docker([
            "exec",
            container_name,
            "cat",
            "/sys/class/net/eth0/statistics/tx_bytes"
        ])

        return {
            "network_received_bytes": int(received),
            "network_transmitted_bytes": int(transmitted)
        }

    # --------------------------------------------------
    # COLLECT DOCKER METRICS
    # --------------------------------------------------

    def collect_metrics(self, container_name: str) -> dict:

        output = self._run_docker([
            "stats",
            "--no-stream",
            "--format",
            "{{json .}}",
            container_name
        ])

        stats = json.loads(output)

        def extract_number(value):
            return float(value.replace("%", "").strip())

        network_io = stats.get("NetIO", "0B / 0B")
        network_parts = network_io.split("/")

        # Collect raw network counters
        network_counters = self._get_network_counters(
            container_name
        )

        return {
            "container_name": stats.get("Name"),
            "container_id": stats.get("ID"),

            "cpu_usage_percent": extract_number(
                stats.get("CPUPerc", "0%")
            ),

            "memory_usage": stats.get("MemUsage"),

            "memory_percent": extract_number(
                stats.get("MemPerc", "0%")
            ),

            "network_io": network_io,

            "network_received": network_parts[0].strip(),

            "network_transmitted": (
                network_parts[1].strip()
                if len(network_parts) > 1 else "0B"
            ),

            # Raw network counters in bytes
            "network_received_bytes": (
                network_counters["network_received_bytes"]
            ),

            "network_transmitted_bytes": (
                network_counters["network_transmitted_bytes"]
            ),

            "block_io": stats.get("BlockIO"),

            "process_count": int(stats.get("PIDs", "0"))
        }

    # --------------------------------------------------
    # CONTAINER HEALTH
    # --------------------------------------------------

    def check_health(self, container_name: str) -> dict:

        output = self._run_docker([
            "inspect",
            container_name
        ])

        container = json.loads(output)[0]
        state = container["State"]

        health = state.get("Health", {}).get(
            "Status", "not_configured"
        )

        return {
            "container_name": container["Name"].lstrip("/"),
            "status": state["Status"],
            "running": state["Running"],
            "health": health,
            "started_at": state["StartedAt"],
            "finished_at": state["FinishedAt"]
        }
