
from datetime import datetime, timezone
import json
import shutil
import subprocess
import time
from urllib.request import urlopen
from io import BytesIO
from html import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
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


# Frontend communication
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


# Register existing API routers
app.include_router(deployment_router)
app.include_router(monitoring_router)


# --------------------------------------------------
# KUBERNETES COMMAND HELPER
# --------------------------------------------------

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


# --------------------------------------------------
# DOCKER STORAGE HELPER
# --------------------------------------------------

def get_docker_storage(container_name):
    """Collect mounted storage information for a Docker container."""

    if not shutil.which("docker"):
        raise RuntimeError("Docker CLI is not available.")

    try:
        result = subprocess.run(
            [
                "docker",
                "inspect",
                container_name,
                "--format",
                "{{json .Mounts}}"
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=15
        )

        mounts = json.loads(result.stdout.strip() or "[]")

        return {
            "container": container_name,
            "persistent_storage": any(
                mount.get("Type") == "volume"
                for mount in mounts
            ),
            "mount_count": len(mounts),
            "mounts": [
                {
                    "type": mount.get("Type"),
                    "name": mount.get("Name"),
                    "source": mount.get("Source"),
                    "destination": mount.get("Destination"),
                    "read_write": mount.get("RW")
                }
                for mount in mounts
            ]
        }

    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            error.stderr.strip()
            or "Docker storage inspection failed."
        )

    except subprocess.TimeoutExpired:
        raise RuntimeError("Docker storage inspection timed out.")


# --------------------------------------------------
# KUBERNETES STORAGE HELPER
# --------------------------------------------------

def get_kubernetes_storage():
    """Collect Kubernetes PVC, PV, StorageClass and pod volume information."""

    pvc_data = json.loads(
        run_kubectl(["get", "pvc", "-o", "json"])
    )

    pv_data = json.loads(
        run_kubectl(["get", "pv", "-o", "json"])
    )

    storage_class_data = json.loads(
        run_kubectl(["get", "storageclass", "-o", "json"])
    )

    pod_data = json.loads(
        run_kubectl([
            "get", "pods",
            "-l", "app=cloud223-sample",
            "-o", "json"
        ])
    )

    pvcs = pvc_data.get("items", [])
    pvs = pv_data.get("items", [])
    storage_classes = storage_class_data.get("items", [])
    pods = pod_data.get("items", [])

    return {
        "persistent_storage": any(
            pvc.get("status", {}).get("phase") == "Bound"
            for pvc in pvcs
        ),

        "persistent_volume_claims": [
            {
                "name": pvc.get("metadata", {}).get("name"),
                "namespace": pvc.get("metadata", {}).get("namespace"),
                "status": pvc.get("status", {}).get("phase"),
                "storage_class": pvc.get("spec", {}).get(
                    "storageClassName"
                ),
                "requested_storage": (
                    pvc.get("spec", {})
                    .get("resources", {})
                    .get("requests", {})
                    .get("storage")
                ),
                "volume_name": pvc.get("spec", {}).get("volumeName")
            }
            for pvc in pvcs
        ],

        "persistent_volumes": [
            {
                "name": pv.get("metadata", {}).get("name"),
                "capacity": pv.get("spec", {}).get("capacity", {}),
                "status": pv.get("status", {}).get("phase"),
                "storage_class": pv.get("spec", {}).get(
                    "storageClassName"
                ),
                "access_modes": pv.get("spec", {}).get(
                    "accessModes", []
                ),
                "reclaim_policy": pv.get("spec", {}).get(
                    "persistentVolumeReclaimPolicy"
                )
            }
            for pv in pvs
        ],

        "storage_classes": [
            {
                "name": storage_class.get(
                    "metadata", {}
                ).get("name"),
                "provisioner": storage_class.get("provisioner"),
                "reclaim_policy": storage_class.get("reclaimPolicy"),
                "volume_binding_mode": storage_class.get(
                    "volumeBindingMode"
                )
            }
            for storage_class in storage_classes
        ],

        "pod_volumes": [
            {
                "pod_name": pod.get("metadata", {}).get("name"),
                "namespace": pod.get("metadata", {}).get("namespace"),
                "volumes": pod.get("spec", {}).get("volumes", [])
            }
            for pod in pods
        ],

        "total_persistent_volume_claims": len(pvcs),
        "total_persistent_volumes": len(pvs),
        "total_storage_classes": len(storage_classes),
        "total_application_pods": len(pods)
    }


# --------------------------------------------------
# HOME API
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "project": "CLOUD-223",
        "message": "Cloud Platform Abstraction System",
        "status": "Running"
    }


# --------------------------------------------------
# HEALTH API
# --------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# --------------------------------------------------
# ENVIRONMENT API
# --------------------------------------------------

@app.get("/api/v1/environments")
def get_environments():
    return {
        "environments": provider_registry.list_providers()
    }


# --------------------------------------------------
# PROVIDER API
# --------------------------------------------------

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


# --------------------------------------------------
# NETWORK LATENCY MEASUREMENT
# --------------------------------------------------

def measure_http_latency(url, samples=5):
    """Measure local HTTP response latency in milliseconds."""

    timings = []
    errors = []

    for _ in range(samples):
        start_time = time.perf_counter()

        try:
            with urlopen(url, timeout=3) as response:
                response.read()

                elapsed_ms = (
                    time.perf_counter() - start_time
                ) * 1000

                timings.append(elapsed_ms)

        except Exception as error:
            errors.append(str(error))

    if not timings:
        return {
            "available": False,
            "endpoint": url,
            "samples": 0,
            "error": errors[-1] if errors else "Latency test failed"
        }

    result = {
        "available": True,
        "endpoint": url,
        "samples": len(timings),
        "average_ms": round(sum(timings) / len(timings), 2),
        "minimum_ms": round(min(timings), 2),
        "maximum_ms": round(max(timings), 2)
    }

    if errors:
        result["failed_samples"] = len(errors)
        result["sample_errors"] = errors

    return result


# --------------------------------------------------
# INFRASTRUCTURE COMPARISON API
# --------------------------------------------------

@app.get("/api/v1/comparison")
def compare_infrastructure():

    comparison = []

    # ----------------------------------------------
    # 1. DOCKER INFORMATION
    # ----------------------------------------------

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

        # Docker storage information
        try:
            docker_data["storage"] = [
                get_docker_storage(
                    container.get("container_name")
                )
                for container in containers
                if container.get("container_name")
            ]

        except (RuntimeError, ValueError) as error:
            docker_data["storage_error"] = str(error)

        # Docker monitoring information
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

        # Docker HTTP response latency
        docker_data["latency"] = measure_http_latency(
            "http://127.0.0.1:8001/health"
        )

    except (RuntimeError, ValueError) as error:
        docker_data = {
            "provider": "local_docker",
            "display_name": "Local Docker",
            "status": "unavailable",
            "integration_mode": "live",
            "error": str(error)
        }

    comparison.append(docker_data)

    # ----------------------------------------------
    # 2. KUBERNETES INFORMATION
    # ----------------------------------------------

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

        # Kubernetes storage information
        try:
            kubernetes_data["storage"] = get_kubernetes_storage()

        except (RuntimeError, ValueError) as error:
            kubernetes_data["storage_error"] = str(error)

        # Kubernetes monitoring information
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

        # Kubernetes HTTP response latency through the local port-forward
        kubernetes_data["latency"] = measure_http_latency(
            "http://127.0.0.1:8005/health"
        )

    except (
        RuntimeError,
        ValueError,
        json.JSONDecodeError
    ) as error:

        kubernetes_data = {
            "provider": "local_kubernetes",
            "display_name": "Minikube Kubernetes",
            "status": "unavailable",
            "integration_mode": "live",
            "error": str(error)
        }

    comparison.append(kubernetes_data)

    # ----------------------------------------------
    # 3. AWS AND AZURE PROVIDERS
    # ----------------------------------------------

    for provider_id in ["aws", "azure"]:

        provider = provider_registry.get_provider(provider_id)

        comparison.append({
            **provider.get_environment_info(),
            "capabilities": provider.get_capabilities()
        })

    # ----------------------------------------------
    # FINAL RESPONSE
    # ----------------------------------------------

    return {
        "success": True,
        "comparison": comparison,
        "generated_at": datetime.now(timezone.utc).isoformat()
    }


# --------------------------------------------------
# INFRASTRUCTURE COMPARISON PDF REPORT
# --------------------------------------------------

@app.get("/api/v1/comparison/report")
def download_comparison_report():
    """Generate a PDF report using the latest live comparison data."""

    try:
        report_data = compare_infrastructure()
        providers = report_data.get("comparison", [])

        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=16 * mm,
            leftMargin=16 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title="CLOUD-223 Infrastructure Comparison Report",
            author="CLOUD-223",
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#17365D"),
            spaceAfter=8,
        )
        section_style = ParagraphStyle(
            "SectionHeading",
            parent=styles["Heading2"],
            textColor=colors.HexColor("#2457A7"),
            spaceBefore=12,
            spaceAfter=6,
        )
        small_style = styles["BodyText"]

        story = [
            Paragraph("CLOUD-223", title_style),
            Paragraph(
                "Infrastructure Comparison Report",
                ParagraphStyle(
                    "Subtitle",
                    parent=styles["Heading2"],
                    alignment=TA_CENTER,
                    spaceAfter=2,
                ),
            ),
            Paragraph(
                "By Team 29",
                ParagraphStyle(
                    "TeamCaption",
                    parent=styles["BodyText"],
                    alignment=TA_RIGHT,
                    fontName="Helvetica-Bold",
                    fontSize=10,
                    leading=12,
                    textColor=colors.HexColor("#17365D"),
                    spaceAfter=8,
                ),
            ),
            Paragraph(
                "Generated: " + escape(report_data.get("generated_at", "Unknown")),
                small_style,
            ),
            Spacer(1, 8),
            Paragraph("Environment Summary", section_style),
        ]

        summary_rows = [["Environment", "Status", "Integration"]]
        for provider in providers:
            summary_rows.append([
                escape(str(provider.get("display_name", provider.get("provider", "Unknown")))),
                escape(str(provider.get("status", "Unknown"))),
                escape(str(provider.get("integration_mode", "—"))),
            ])

        summary_table = Table(summary_rows, colWidths=[75 * mm, 42 * mm, 55 * mm], repeatRows=1)
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D6DEEA")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6FA")]),
            ("PADDING", (0, 0), (-1, -1), 7),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.extend([summary_table, Spacer(1, 10)])

        for provider in providers:
            name = provider.get("display_name", provider.get("provider", "Environment"))
            metrics = provider.get("application_metrics") or {}
            latency = provider.get("latency") or {}
            storage = provider.get("storage") or {}

            story.append(Paragraph(escape(str(name)), section_style))

            rows = [["Metric", "Value"]]
            rows.append(["Status", str(provider.get("status", "—"))])
            rows.append(["Integration mode", str(provider.get("integration_mode", "—"))])

            if provider.get("provider") == "local_docker":
                rows.extend([
                    ["Total containers", str(provider.get("total_containers", "—"))],
                    ["Running containers", str(provider.get("running_containers", "—"))],
                    ["Stopped containers", str(provider.get("stopped_containers", "—"))],
                    ["CPU usage", str(metrics.get("cpu_usage_percent", "—")) + ("%" if metrics.get("cpu_usage_percent") is not None else "")],
                    ["Memory usage", str(metrics.get("memory_usage", "—"))],
                    ["Cumulative network I/O", str(metrics.get("network_io", "—"))],
                    ["Block I/O", str(metrics.get("block_io", "—"))],
                ])
                test_storage = next(
                    (entry for entry in storage if entry.get("container") == "cloud223-storage-test"),
                    None,
                ) if isinstance(storage, list) else None
                if test_storage:
                    volume = next(
                        (mount for mount in test_storage.get("mounts", []) if mount.get("type") == "volume"),
                        {},
                    )
                    rows.append(["Persistent storage", "Yes" if test_storage.get("persistent_storage") else "No"])
                    rows.append(["Docker volume", str(volume.get("name", "—"))])
                    rows.append(["Storage mount", str(volume.get("destination", "—"))])

            elif provider.get("provider") == "local_kubernetes":
                rows.extend([
                    ["Total nodes", str(provider.get("total_nodes", "—"))],
                    ["Ready nodes", str(provider.get("ready_nodes", "—"))],
                    ["Application pods", str(provider.get("total_application_pods", "—"))],
                    ["Running pods", str(provider.get("running_application_pods", "—"))],
                    ["CPU usage", str(metrics.get("cpu_usage", "—"))],
                    ["Memory usage", str(metrics.get("memory_usage", "—"))],
                    ["Cumulative network received", str(metrics.get("network_received_bytes", "—")) + " bytes"],
                    ["Cumulative network transmitted", str(metrics.get("network_transmitted_bytes", "—")) + " bytes"],
                ])
                if isinstance(storage, dict):
                    rows.append(["Persistent storage", "Yes" if storage.get("persistent_storage") else "No"])
                    for pvc in storage.get("persistent_volume_claims", []):
                        rows.append(["PVC " + str(pvc.get("name", "")), str(pvc.get("status", "—")) + " · " + str(pvc.get("requested_storage", "—"))])

            if latency.get("available"):
                rows.extend([
                    ["HTTP latency average", str(latency.get("average_ms", "—")) + " ms"],
                    ["HTTP latency minimum", str(latency.get("minimum_ms", "—")) + " ms"],
                    ["HTTP latency maximum", str(latency.get("maximum_ms", "—")) + " ms"],
                    ["Latency samples", str(latency.get("samples", "—"))],
                ])
            elif latency:
                rows.append(["HTTP latency", "Unavailable: " + str(latency.get("error", "No measurement"))])

            if provider.get("error"):
                rows.append(["Provider error", str(provider["error"])])

            safe_rows = [
                [Paragraph(escape(str(cell)), small_style) for cell in row]
                for row in rows
            ]
            detail_table = Table(safe_rows, colWidths=[65 * mm, 107 * mm], repeatRows=1)
            detail_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D6DEEA")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            story.append(detail_table)
            # Evidence-based conclusion: compare the measured HTTP latency only.
        docker_result = next(
            (item for item in providers if item.get("provider") == "local_docker"),
            None,
        )
        kubernetes_result = next(
            (item for item in providers if item.get("provider") == "local_kubernetes"),
            None,
        )

        story.append(Paragraph("Comparison Conclusion", section_style))

        docker_latency = (docker_result or {}).get("latency") or {}
        kubernetes_latency = (kubernetes_result or {}).get("latency") or {}

        if docker_latency.get("available") and kubernetes_latency.get("available"):
            docker_avg = docker_latency.get("average_ms")
            kubernetes_avg = kubernetes_latency.get("average_ms")

            if isinstance(docker_avg, (int, float)) and isinstance(kubernetes_avg, (int, float)):
                conclusion_rows = [
                    ["Measured result", "Average HTTP latency"],
                    ["Local Docker", f"{docker_avg:.2f} ms"],
                    ["Minikube Kubernetes", f"{kubernetes_avg:.2f} ms"],
                ]
                conclusion_table = Table(
                    conclusion_rows,
                    colWidths=[85 * mm, 87 * mm],
                    repeatRows=1,
                )
                conclusion_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D6DEEA")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6FA")]),
                    ("PADDING", (0, 0), (-1, -1), 7),
                ]))
                story.append(conclusion_table)
                story.append(Spacer(1, 6))

                if docker_avg < kubernetes_avg:
                    winner = "Local Docker"
                    faster_value = docker_avg
                    slower_value = kubernetes_avg
                elif kubernetes_avg < docker_avg:
                    winner = "Minikube Kubernetes"
                    faster_value = kubernetes_avg
                    slower_value = docker_avg
                else:
                    winner = None

                if winner:
                    difference_percent = (
                        (slower_value - faster_value) / slower_value * 100
                        if slower_value > 0 else 0
                    )
                    conclusion_text = (
                        f"<b>Best observed response time: {winner}.</b> "
                        f"It recorded the lower average HTTP latency in this test "
                        f"({faster_value:.2f} ms versus {slower_value:.2f} ms), "
                        f"approximately {difference_percent:.1f}% lower."
                    )
                else:
                    conclusion_text = (
                        "<b>Result: Equal average HTTP latency</b> in the measurements "
                        "collected for this report."
                    )

                story.append(Paragraph(conclusion_text, small_style))
                story.append(Spacer(1, 4))
                story.append(Paragraph(
                    "Interpretation: This identifies the environment with the better "
                    "measured response time for the tested local health endpoint only. "
                    "It does not prove that the environment is universally better for "
                    "all applications, workloads, storage operations, or network conditions.",
                    styles["Italic"],
                ))
            else:
                story.append(Paragraph(
                    "A best-performing environment could not be determined because "
                    "the latency values were not numeric.",
                    small_style,
                ))
        else:
            story.append(Paragraph(
                "A best-performing environment could not be determined because valid "
                "latency measurements were not available for both Docker and Kubernetes.",
                small_style,
            ))

        story.append(Spacer(1, 8))
        story.append(Paragraph(
            "Note: Docker and Minikube measurements are collected from the local development environment. "
            "AWS and Azure entries are local simulations unless a real provider connection is configured.",
            styles["Italic"],
        ))

        document.build(story)
        buffer.seek(0)

        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="CLOUD-223-Infrastructure-Comparison.pdf"'
            },
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"PDF report generation failed: {error}",
        )
