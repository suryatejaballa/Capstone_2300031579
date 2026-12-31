
from typing import Any

from .base import CloudProviderAdapter


class AzureAdapter(CloudProviderAdapter):

    @property
    def provider_id(self) -> str:
        return "azure"

    @property
    def display_name(self) -> str:
        return "Microsoft Azure"

    def get_environment_info(self) -> dict[str, Any]:
        return {
            "provider": self.provider_id,
            "display_name": self.display_name,
            "status": "not_connected",
            "integration_mode": "local_simulation",
            "description": "Azure adapter initialized locally. "
                           "Real Azure integration is not configured."
        }

    def get_capabilities(self) -> list[str]:
        return [
            "container_deployment",
            "infrastructure_information",
            "application_monitoring"
        ]
