
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import re

from app.deployment.manager import deployment_manager


router = APIRouter(
    prefix="/api/v1/deployments",
    tags=["Deployments"]
)


class DeploymentRequest(BaseModel):

    provider: str = "docker"
    image: str = "cloud223-sample:1.0"

    container_name: str = Field(
        default="cloud223-test-deployment",
        min_length=1,
        max_length=50
    )

    host_port: int = Field(default=8002, ge=1024, le=65535)
    container_port: int = Field(default=8000, ge=1, le=65535)


def validate_container_name(container_name):

    if not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9_.-]*",
        container_name
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid container name"
        )


@router.post("/")
def create_deployment(request: DeploymentRequest):

    validate_container_name(request.container_name)

    if not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9._:/-]*",
        request.image
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid Docker image name"
        )

    try:
        result = deployment_manager.deploy(
            provider=request.provider,
            image=request.image,
            container_name=request.container_name,
            host_port=request.host_port,
            container_port=request.container_port
        )

        return {
            "success": True,
            "message": "Application deployed successfully",
            "deployment": result
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error))


@router.get("/containers")
def get_containers():

    try:
        containers = deployment_manager.list_containers()

        return {
            "success": True,
            "count": len(containers),
            "containers": containers
        }

    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error))


@router.post("/containers/{container_name}/stop")
def stop_container(container_name: str):

    validate_container_name(container_name)

    try:
        result = deployment_manager.stop_container(container_name)

        return {
            "success": True,
            "message": "Container stopped successfully",
            "container": result
        }

    except RuntimeError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/containers/{container_name}/restart")
def restart_container(container_name: str):

    validate_container_name(container_name)

    try:
        result = deployment_manager.restart_container(container_name)

        return {
            "success": True,
            "message": "Container restarted successfully",
            "container": result
        }

    except RuntimeError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.delete("/containers/{container_name}")
def delete_container(container_name: str):

    validate_container_name(container_name)

    try:
        result = deployment_manager.delete_container(container_name)

        return {
            "success": True,
            "message": "Container deleted successfully",
            "container": result
        }

    except RuntimeError as error:
        raise HTTPException(status_code=400, detail=str(error))
