
import json
import shutil
import subprocess
import uuid

from .base import DeploymentAdapter


class DockerDeploymentAdapter(DeploymentAdapter):

    def _run(self, command, timeout=60):
        if not shutil.which("docker"):
            raise RuntimeError("Docker CLI is not installed or not available.")

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True,
                timeout=timeout
            )
            return result.stdout.strip()

        except subprocess.CalledProcessError as error:
            raise RuntimeError(
                error.stderr.strip() or "Docker command failed."
            )

        except subprocess.TimeoutExpired:
            raise RuntimeError("Docker command timed out.")

    def deploy(self, image, container_name, host_port, container_port):

        if not container_name:
            container_name = f"cloud223-{uuid.uuid4().hex[:8]}"

        output = self._run([
            "docker", "run", "-d",
            "--name", container_name,
            "-p", f"127.0.0.1:{host_port}:{container_port}",
            image
        ], timeout=120)

        return {
            "deployment_id": output,
            "container_name": container_name,
            "provider": "local_docker",
            "image": image,
            "status": "running",
            "endpoint": f"http://localhost:{host_port}"
        }

    def list_containers(self):

        output = self._run([
            "docker", "ps", "-a",
            "--format", "{{json .}}"
        ])

        containers = []

        for line in output.splitlines():
            if line.strip():
                item = json.loads(line)

                containers.append({
                    "container_id": item.get("ID", ""),
                    "container_name": item.get("Names", ""),
                    "image": item.get("Image", ""),
                    "status": item.get("Status", ""),
                    "state": (
                        item.get("Status", "").split()[0].lower()
                        if item.get("Status") else "unknown"
                    ),
                    "ports": item.get("Ports", "")
                })

        return containers

    def stop_container(self, container_name):
        self._run(["docker", "stop", container_name])
        return {
            "container_name": container_name,
            "status": "stopped"
        }

    def restart_container(self, container_name):
        self._run(["docker", "restart", container_name])
        return {
            "container_name": container_name,
            "status": "running"
        }

    def delete_container(self, container_name):
        self._run(["docker", "rm", "-f", container_name])
        return {
            "container_name": container_name,
            "status": "deleted"
        }
