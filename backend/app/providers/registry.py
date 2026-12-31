
from .base import CloudProviderAdapter
from .aws import AWSAdapter
from .azure import AzureAdapter


class ProviderRegistry:
    """
    Registers and manages cloud provider adapters.
    """

    def __init__(self):
        self._providers: dict[str, CloudProviderAdapter] = {}

        self.register(AWSAdapter())
        self.register(AzureAdapter())

    def register(self, adapter: CloudProviderAdapter) -> None:
        self._providers[adapter.provider_id] = adapter

    def get_provider(self, provider_id: str) -> CloudProviderAdapter:
        provider = self._providers.get(provider_id.lower())

        if provider is None:
            raise KeyError(f"Unknown cloud provider: {provider_id}")

        return provider

    def list_providers(self) -> list[dict]:
        return [
            {
                **provider.get_environment_info(),
                "capabilities": provider.get_capabilities()
            }
            for provider in self._providers.values()
        ]


provider_registry = ProviderRegistry()
