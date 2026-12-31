
from abc import ABC, abstractmethod
from typing import Any


class CloudProviderAdapter(ABC):
    """
    Common interface for all cloud provider adapters.

    Each provider must implement these methods.
    """

    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass

    @property
    @abstractmethod
    def display_name(self) -> str:
        pass

    @abstractmethod
    def get_environment_info(self) -> dict[str, Any]:
        pass

    @abstractmethod
    def get_capabilities(self) -> list[str]:
        pass
