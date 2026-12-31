
from .docker import DockerDeploymentAdapter


class DeploymentManager:

    def __init__(self):
        self.adapters = {
            "docker": DockerDeploymentAdapter()
        }

    def get_adapter(self, provider="docker"):
        adapter = self.adapters.get(provider.lower())

        if adapter is None:
            raise ValueError(
                f"Unsupported deployment provider: {provider}"
            )

        return adapter

    def deploy(
        self,
        provider,
        image,
        container_name,
        host_port,
        container_port
    ):
        adapter = self.get_adapter(provider)

        return adapter.deploy(
            image=image,
            container_name=container_name,
            host_port=host_port,
            container_port=container_port
        )

    def list_containers(self):
        return self.get_adapter().list_containers()

    def stop_container(self, container_name):
        return self.get_adapter().stop_container(container_name)

    def restart_container(self, container_name):
        return self.get_adapter().restart_container(container_name)

    def delete_container(self, container_name):
        return self.get_adapter().delete_container(container_name)


deployment_manager = DeploymentManager()
