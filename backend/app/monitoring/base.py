from abc import ABC, abstractmethod
from typing import Any


class MonitoringAdapter(ABC):

    @abstractmethod
    def collect_metrics(self, container_name: str) -> dict[str, Any]:
        pass

    @abstractmethod
    def check_health(self, container_name: str) -> dict[str, Any]:
        pass