
import re

from fastapi import APIRouter, HTTPException

from app.monitoring.manager import monitoring_manager


router = APIRouter(
    prefix="/api/v1/monitoring",
    tags=["Monitoring"]
)


def validate_resource_name(name: str):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name):
        raise HTTPException(
            status_code=422,
            detail="Invalid resource name"
        )


def get_resource_metrics(provider: str, resource_name: str):
    validate_resource_name(resource_name)

    try:
        metrics = monitoring_manager.get_metrics(
            provider,
            resource_name
        )

        return {
            "success": True,
            "provider": provider,
            "metrics": metrics
        }

    except (RuntimeError, ValueError) as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )


def get_resource_health(provider: str, resource_name: str):
    validate_resource_name(resource_name)

    try:
        health = monitoring_manager.get_health(
            provider,
            resource_name
        )

        return {
            "success": True,
            "provider": provider,
            "health": health
        }

    except (RuntimeError, ValueError) as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )


# Existing Docker endpoints – preserved.
@router.get("/{container_name}")
def get_container_metrics(container_name: str):
    return get_resource_metrics("docker", container_name)


@router.get("/{container_name}/health")
def get_container_health(container_name: str):
    return get_resource_health("docker", container_name)


# New Kubernetes endpoints.
@router.get("/kubernetes/{pod_name}")
def get_kubernetes_metrics(pod_name: str):
    return get_resource_metrics("kubernetes", pod_name)


@router.get("/kubernetes/{pod_name}/health")
def get_kubernetes_health(pod_name: str):
    return get_resource_health("kubernetes", pod_name)
