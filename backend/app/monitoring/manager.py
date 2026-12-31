
from .docker_monitor import DockerMonitor
from .kubernetes_monitor import KubernetesMonitor


class MonitoringManager:

    def __init__(self):
        self.adapters = {
            "docker": DockerMonitor(),
            "kubernetes": KubernetesMonitor()
        }

    def get_metrics(self, provider: str, container_name: str):
        adapter = self.adapters.get(provider.lower())

        if adapter is None:
            raise ValueError(
                f"Unsupported monitoring provider: {provider}"
            )

        return adapter.collect_metrics(container_name)

    def get_health(self, provider: str, container_name: str):
        adapter = self.adapters.get(provider.lower())

        if adapter is None:
            raise ValueError(
                f"Unsupported monitoring provider: {provider}"
            )

        return adapter.check_health(container_name)


monitoring_manager = MonitoringManager()
