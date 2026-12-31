from abc import ABC, abstractmethod
from typing import Any


class DeploymentAdapter(ABC):
    """
    Common interface for deployment platforms.
    """

    @abstractmethod
    def deploy(
        self,
        image: str,
        container_name: str,
        host_port: int,
        container_port: int
    ) -> dict[str, Any]:
        pass