
from datetime import datetime, timezone
import json
import shutil
import subprocess

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.providers.registry import provider_registry
from app.deployment.manager import deployment_manager
from app.monitoring.manager import monitoring_manager

from app.api.deployments import router as deployment_router
from app.api.monitoring import router as monitoring_router


app = FastAPI(
    title="CLOUD-223",
    description=(
        "Application Platform Abstraction Over "
        "Heterogeneous Cloud Infrastructure"
    ),
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(deployment_router)
app.include_router(monitoring_router)


def run_kubectl(command):
    if not shutil.which("kubectl"):
        raise RuntimeError("kubectl CLI is not available.")

    try:
        result = subprocess.run(
            ["kubectl"] + command,
            capture_output=True,
            text=True,
            check=True,
            timeout=30
        )
        return result.stdout.strip()

    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            error.stderr.strip() or "kubectl command failed."
        )

    except subprocess.TimeoutExpired:
        raise RuntimeError("kubectl command timed out.")


@app.get("/")
def home():
    return {
        "project": "CLOUD-223",
        "message": "Cloud Platform Abstraction System",
        "status": "Running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/api/v1/environments")
def get_environments():
    return {
        "environments": provider_registry.list_providers()
    }


@app.get("/api/v1/providers")
def get_providers():
    providers = provider_registry.list_providers()

    return {
        "total_providers": len(providers),
        "integration_mode": "local_simulation",
        "providers": providers
    }


@app.get("/api/v1/providers/{provider_id}")
def get_provider(provider_id: str):
    try:
        provider = provider_registry.get_provider(provider_id)

        return {
            **provider.get_environment_info(),
            "capabilities": provider.get_capabilities()
        }

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail=f"Provider '{provider_id}' not found"
        )


@app.get("/api/v1/comparison")
def compare_infrastructure():

    comparison = []

    # 1. Collect live Docker information.
    try:
        containers = deployment_manager.list_containers()

        running = sum(
            1 for container in containers
            if str(container.get("state", "")).lower()
            in ("running", "up")
        )

        docker_data = {
            "provider": "local_docker",
            "display_name": "Local Docker",
            "status": "available",
            "integration_mode": "live",
            "total_containers": len(containers),
            "running_containers": running,
            "stopped_containers": len(containers) - running,
            "images_in_use": len(set(
                container.get("image")
                for container in containers
                if container.get("image")
            ))
        }

        try:
            docker_metrics = monitoring_manager.get_metrics(
                "docker",
                "cloud223-docker-review"
            )
            docker_health = monitoring_manager.get_health(
                "docker",
                "cloud223-docker-review"
            )

            docker_data["application_metrics"] = docker_metrics
            docker_data["application_health"] = docker_health

        except (RuntimeError, ValueError) as error:
            docker_data["monitoring_error"] = str(error)

    except (RuntimeError, ValueError) as error:
        docker_data = {
            "provider": "local_docker",
            "display_name": "Local Docker",
            "status": "unavailable",
            "integration_mode": "live",
            "error": str(error)
        }

    comparison.append(docker_data)

    # 2. Collect live Kubernetes information.
    try:
        node_output = run_kubectl([
            "get", "nodes", "-o", "json"
        ])
        node_data = json.loads(node_output)
        nodes = node_data.get("items", [])

        pod_output = run_kubectl([
            "get", "pods",
            "-l", "app=cloud223-sample",
            "-o", "json"
        ])
        pod_data = json.loads(pod_output)
        pods = pod_data.get("items", [])

        ready_nodes = sum(
            1 for node in nodes
            if any(
                condition.get("type") == "Ready"
                and condition.get("status") == "True"
                for condition in node.get("status", {}).get(
                    "conditions", []
                )
            )
        )

        running_pods = sum(
            1 for pod in pods
            if pod.get("status", {}).get("phase") == "Running"
        )

        kubernetes_data = {
            "provider": "local_kubernetes",
            "display_name": "Minikube Kubernetes",
            "status": "available",
            "integration_mode": "live",
            "total_nodes": len(nodes),
            "ready_nodes": ready_nodes,
            "total_application_pods": len(pods),
            "running_application_pods": running_pods,
            "nodes": [
                {
                    "name": node.get("metadata", {}).get("name"),
                    "architecture": node.get("status", {}).get(
                        "nodeInfo", {}
                    ).get("architecture"),
                    "operating_system": node.get("status", {}).get(
                        "nodeInfo", {}
                    ).get("osImage"),
                    "container_runtime": node.get("status", {}).get(
                        "nodeInfo", {}
                    ).get("containerRuntimeVersion"),
                    "kubernetes_version": node.get("status", {}).get(
                        "nodeInfo", {}
                    ).get("kubeletVersion")
                }
                for node in nodes
            ]
        }

        try:
            kubernetes_metrics = monitoring_manager.get_metrics(
                "kubernetes",
                "cloud223-sample"
            )
            kubernetes_health = monitoring_manager.get_health(
                "kubernetes",
                "cloud223-sample"
            )

            kubernetes_data["application_metrics"] = kubernetes_metrics
            kubernetes_data["application_health"] = kubernetes_health

        except (RuntimeError, ValueError) as error:
            kubernetes_data["monitoring_error"] = str(error)

    except (RuntimeError, ValueError, json.JSONDecodeError) as error:
        kubernetes_data = {
            "provider": "local_kubernetes",
            "display_name": "Minikube Kubernetes",
            "status": "unavailable",
            "integration_mode": "live",
            "error": str(error)
        }

    comparison.append(kubernetes_data)

    # 3. Keep AWS and Azure registered, clearly marked by their adapters.
    for provider_id in ["aws", "azure"]:
        provider = provider_registry.get_provider(provider_id)

        comparison.append({
            **provider.get_environment_info(),
            "capabilities": provider.get_capabilities()
        })

    return {
        "success": True,
        "comparison": comparison,
        "generated_at": datetime.now(timezone.utc).isoformat()
    }
