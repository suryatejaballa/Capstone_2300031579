
from typing import Any

from .base import CloudProviderAdapter


class AWSAdapter(CloudProviderAdapter):

    @property
    def provider_id(self) -> str:
        return "aws"

    @property
    def display_name(self) -> str:
        return "Amazon Web Services"

    def get_environment_info(self) -> dict[str, Any]:
        return {
            "provider": self.provider_id,
            "display_name": self.display_name,
            "status": "not_connected",
            "integration_mode": "local_simulation",
            "description": "AWS adapter initialized locally. "
                           "Real AWS integration is not configured."
        }

    def get_capabilities(self) -> list[str]:
        return [
            "container_deployment",
            "infrastructure_information",
            "application_monitoring"
        ]
