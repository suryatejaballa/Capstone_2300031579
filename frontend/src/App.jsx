import React, { useEffect, useState } from "react";
import "./App.css";

const API_URL = "http://localhost:8000";

function App() {
  const previousNetworkReading = React.useRef(null);
  const previousComparisonNetwork = React.useRef({});
  const [comparisonNetworkRates, setComparisonNetworkRates] = useState({});
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState("");
  const [health, setHealth] = useState("Checking...");
  const [environments, setEnvironments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [lastUpdated, setLastUpdated] = useState("Not checked yet");
  const [error, setError] = useState("");

  // Deployment states
  const [deploymentLoading, setDeploymentLoading] = useState(false);
  const [deploymentResult, setDeploymentResult] = useState(null);
  const [deploymentError, setDeploymentError] = useState("");

  const [deploymentForm, setDeploymentForm] = useState({
    provider: "docker",
    image: "cloud223-sample:1.0",
    container_name: "cloud223-docker-review",
    host_port: 8003,
    container_port: 8000,
  });

  // Monitoring states
const [monitoredContainer, setMonitoredContainer] = useState(
  "cloud223-docker-review"
);
  const [metrics, setMetrics] = useState(null);

  const [networkRates, setNetworkRates] = useState({
  received: 0,
  transmitted: 0,
});

  const [containerHealth, setContainerHealth] = useState(null);
  const [monitoringLoading, setMonitoringLoading] = useState(false);
  const [monitoringError, setMonitoringError] = useState("");
  const [monitoringUpdated, setMonitoringUpdated] = useState("");

    // Infrastructure comparison states
  const [comparisonData, setComparisonData] = useState([]);
  const [comparisonLoading, setComparisonLoading] = useState(false);
  const [comparisonError, setComparisonError] = useState("");
  const [comparisonUpdated, setComparisonUpdated] = useState("");

  // Container management states
  const [containers, setContainers] = useState([]);
  const [containersLoading, setContainersLoading] = useState(false);
  const [containerAction, setContainerAction] = useState("");
  const [containerMessage, setContainerMessage] = useState("");
  const [containerError, setContainerError] = useState("");

  // Load backend health and cloud environments
  async function loadDashboard() {
    setLoading(true);
    setError("");

    try {
      const [healthResponse, environmentResponse] = await Promise.all([
        fetch(`${API_URL}/health`),
        fetch(`${API_URL}/api/v1/environments`)
      ]);

      if (!healthResponse.ok || !environmentResponse.ok) {
        throw new Error("Backend returned an unsuccessful response.");
      }

      const healthData = await healthResponse.json();
      const environmentData = await environmentResponse.json();

      setHealth(healthData.status || "Unknown");
      setEnvironments(environmentData.environments || []);
      setLastUpdated(new Date().toLocaleTimeString());
    } catch (err) {
      setHealth("Disconnected");
      setError(
        "Cannot connect to FastAPI. Check that the backend is running on port 8000."
      );
    } finally {
      setLoading(false);
    }
  }

  // Deploy an application through the backend
  async function handleDeploy(event) {
    event.preventDefault();

    setDeploymentLoading(true);
    setDeploymentError("");
    setDeploymentResult(null);

    try {
      const response = await fetch(
        `${API_URL}/api/v1/deployments/`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            ...deploymentForm,
            host_port: Number(deploymentForm.host_port),
            container_port: Number(deploymentForm.container_port),
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Deployment failed.");
      }

      setDeploymentResult(data);

      // Automatically monitor the newly deployed container
      setMonitoredContainer(deploymentForm.container_name);
      await loadContainers();
    } catch (err) {
      setDeploymentError(err.message);
    } finally {
      setDeploymentLoading(false);
    }
  }

  // Retrieve actual Docker metrics and container health
  async function loadMonitoring() {
    if (!monitoredContainer.trim()) {
      return;
    }

    setMonitoringLoading(true);
    setMonitoringError("");

    try {
      const encodedName = encodeURIComponent(monitoredContainer.trim());

      const [metricsResponse, healthResponse] = await Promise.all([
        fetch(`${API_URL}/api/v1/monitoring/${encodedName}`),
        fetch(`${API_URL}/api/v1/monitoring/${encodedName}/health`)
      ]);

      const metricsData = await metricsResponse.json();
      const healthData = await healthResponse.json();

      if (!metricsResponse.ok) {
        throw new Error(
          metricsData.detail || "Unable to retrieve container metrics."
        );
      }

      if (!healthResponse.ok) {
        throw new Error(
          healthData.detail || "Unable to retrieve container health."
        );
      }

      const currentMetrics = metricsData.metrics;
      const now = Date.now();

      const currentReading = {
        received: Number(currentMetrics.network_received_bytes || 0),
        transmitted: Number(currentMetrics.network_transmitted_bytes || 0),
        time: now,
      };

      if (previousNetworkReading.current) {
        const previous = previousNetworkReading.current;
        const elapsedSeconds = (now - previous.time) / 1000;

        if (elapsedSeconds > 0) {
          setNetworkRates({
            received: Math.max(
              0,
              (currentReading.received - previous.received) / elapsedSeconds
            ),
            transmitted: Math.max(
              0,
              (currentReading.transmitted - previous.transmitted) / elapsedSeconds
            ),
          });
        }
      }

      previousNetworkReading.current = currentReading;

      setMetrics(currentMetrics);
      setContainerHealth(healthData.health);
      setMonitoringUpdated(new Date().toLocaleTimeString());
    } catch (err) {
      setMetrics(null);
      setNetworkRates({ received: 0, transmitted: 0 });
      previousNetworkReading.current = null;
      setContainerHealth(null);
      setMonitoringError(err.message);
    } finally {
      setMonitoringLoading(false);
    }
  }

  // Load all Docker containers, including stopped containers
  async function loadContainers() {
    setContainersLoading(true);
    setContainerError("");

    try {
      const response = await fetch(`${API_URL}/api/v1/deployments/containers`);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to load Docker containers.");
      }

      setContainers(data.containers || []);
    } catch (err) {
      setContainerError(err.message);
    } finally {
      setContainersLoading(false);
    }
  }

  // Retrieve live Docker and Kubernetes infrastructure comparison
  async function loadComparison() {
    setComparisonLoading(true);
    setComparisonError("");

    try {
      const response = await fetch(`${API_URL}/api/v1/comparison`);
      const data = await response.json();

      if (!response.ok || !data.success) {
        throw new Error(
          data.detail || "Unable to load infrastructure comparison."
        );
      }

      const currentComparison = data.comparison || [];
      const now = Date.now();
      const nextRates = {};

      currentComparison.forEach((item) => {
        if (
          item.provider !== "local_docker" &&
          item.provider !== "local_kubernetes"
        ) {
          return;
        }

        const metrics = item.application_metrics || {};
        const received = Number(metrics.network_received_bytes);
        const transmitted = Number(metrics.network_transmitted_bytes);
        const previous = previousComparisonNetwork.current[item.provider];

        if (
          Number.isFinite(received) &&
          Number.isFinite(transmitted) &&
          previous &&
          now > previous.time
        ) {
          const elapsedSeconds = (now - previous.time) / 1000;
          nextRates[item.provider] = {
            received: Math.max(0, (received - previous.received) / elapsedSeconds),
            transmitted: Math.max(0, (transmitted - previous.transmitted) / elapsedSeconds),
          };
        } else {
          nextRates[item.provider] = { received: 0, transmitted: 0 };
        }

        if (Number.isFinite(received) && Number.isFinite(transmitted)) {
          previousComparisonNetwork.current[item.provider] = {
            received,
            transmitted,
            time: now,
          };
        }
      });

      setComparisonNetworkRates(nextRates);
      setComparisonData(currentComparison);
      setComparisonUpdated(new Date().toLocaleTimeString());
    } catch (err) {
      setComparisonError(err.message);
    } finally {
      setComparisonLoading(false);
    }
  }

  // Download the latest infrastructure comparison as a PDF report
  async function downloadComparisonReport() {
    setReportLoading(true);
    setReportError("");

    try {
      const response = await fetch(`${API_URL}/api/v1/comparison/report`);

      if (!response.ok) {
        let message = "Unable to generate the comparison PDF.";
        try {
          const data = await response.json();
          message = data.detail || message;
        } catch {
          // Keep the default error message when the response is not JSON.
        }
        throw new Error(message);
      }

      const pdfBlob = await response.blob();
      const downloadUrl = window.URL.createObjectURL(pdfBlob);
      const link = document.createElement("a");
      link.href = downloadUrl;
      link.download = "CLOUD-223-Infrastructure-Comparison.pdf";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(downloadUrl);
    } catch (err) {
      setReportError(err.message);
    } finally {
      setReportLoading(false);
    }
  }

  // Stop, restart, or delete a Docker container
  async function manageContainer(containerName, action) {
    if (action === "delete") {
      const confirmed = window.confirm(
        `Delete container "${containerName}"? This cannot be undone.`
      );
      if (!confirmed) return;
    }

    const actionKey = `${containerName}:${action}`;
    setContainerAction(actionKey);
    setContainerMessage("");
    setContainerError("");

    try {
      const url = `${API_URL}/api/v1/deployments/containers/${encodeURIComponent(containerName)}`;
      const response = await fetch(
        action === "delete" ? url : `${url}/${action}`,
        { method: action === "delete" ? "DELETE" : "POST" }
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || `Unable to ${action} container.`);
      }

      setContainerMessage(data.message || `Container ${action} successful.`);
      await loadContainers();

      if (containerName === monitoredContainer) {
        if (action === "delete" || action === "stop") {
          setMetrics(null);
          setContainerHealth(null);
        } else {
          await loadMonitoring();
        }
      }
    } catch (err) {
      setContainerError(err.message);
    } finally {
      setContainerAction("");
    }
  }

  // Initial dashboard loading and automatic comparison refresh
  useEffect(() => {
    loadDashboard();
    loadContainers();
    loadComparison();

    const containerInterval = setInterval(loadContainers, 5000);
    const comparisonInterval = setInterval(loadComparison, 10000);

    return () => {
      clearInterval(containerInterval);
      clearInterval(comparisonInterval);
    };
  }, []);

  // Automatically refresh monitoring every 5 seconds
  useEffect(() => {
    loadMonitoring();

    const interval = setInterval(() => {
      loadMonitoring();
    }, 5000);

    return () => clearInterval(interval);
  }, [monitoredContainer]);

  const aws = environments.find(
    (item) => item.provider?.toLowerCase() === "aws"
  );

  const azure = environments.find(
    (item) => item.provider?.toLowerCase() === "azure"
  );

  function statusLabel(status) {
    if (status === "connected") return "Connected";
    if (status === "not_connected") return "Not Connected";
    return status || "Unknown";
  }

  function metricBar(value) {
    const number = Number(value) || 0;
    return Math.min(Math.max(number, 0), 100);
  }

  return (
    <div className="app-shell">

      {/* Sidebar */}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">C</div>
          <div>
            <h2>CLOUD-223</h2>
            <span>Multi-Cloud Platform</span>
          </div>
        </div>

        <nav className="navigation">
          <a className="active" href="#overview">▦ Overview</a>
          <a href="#environments">☁ Cloud Environments</a>
          <a href="#deployment">⇧ Deployments</a>
          <a href="#containers">▣ Container Management</a>
          <a href="#comparison">⇄ Infrastructure Comparison</a>
          <a href="#monitoring">◷ Monitoring</a>
        </nav>

        <div className="sidebar-footer">
          <span className="online-dot"></span>
          Local Development
        </div>
      </aside>

      {/* Main content */}
      <main className="main-content">

        <header className="topbar">
          <div>
            <p className="eyebrow">
              APPLICATION PLATFORM ABSTRACTION
            </p>
            <h1>Cloud Management Dashboard</h1>
            <p className="subtitle">
              Manage and monitor heterogeneous cloud infrastructure from one platform.
            </p>
          </div>

          <button
            className="refresh-button"
            onClick={() => {
              loadDashboard();
              loadMonitoring();
              loadContainers();
              loadComparison();
            }}
            disabled={loading}
          >
            {loading ? "Refreshing..." : "↻ Refresh"}
          </button>
        </header>

        {error && (
          <div className="error-message">{error}</div>
        )}

        {/* System overview */}
        <section id="overview">
          <div className="section-heading">
            <div>
              <h2>System Overview</h2>
              <p>Current application and infrastructure status</p>
            </div>
            <span className="update-time">
              Updated: {lastUpdated}
            </span>
          </div>

          <div className="stats-grid">

            <div className="stat-card">
              <span className="stat-icon blue">⌘</span>
              <p>Project</p>
              <h3>CLOUD-223</h3>
              <small>Multi-cloud abstraction</small>
            </div>

            <div className="stat-card">
              <span className="stat-icon green">♥</span>
              <p>Backend Health</p>
              <h3>{health}</h3>
              <small>FastAPI · Port 8000</small>
            </div>

            <div className="stat-card">
              <span className="stat-icon purple">☁</span>
              <p>Cloud Providers</p>
              <h3>{environments.length}</h3>
              <small>Registered providers</small>
            </div>

            <div className="stat-card">
              <span className="stat-icon orange">⇧</span>
              <p>Deployments</p>
              <h3>{deploymentResult ? "1+" : "Docker"}</h3>
              <small>Deployment module</small>
            </div>

          </div>
        </section>

        {/* Cloud environments */}
        <section id="environments" className="content-section">
          <div className="section-heading">
            <div>
              <h2>Cloud Environments</h2>
              <p>Registered cloud service providers</p>
            </div>
          </div>

          <div className="cloud-grid">

            <div className="cloud-card">
              <div className="cloud-card-header">
                <div className="provider-icon aws-icon">AWS</div>

                <span className={`status-pill ${
                  aws?.status === "connected" ? "connected" : "pending"
                }`}>
                  {statusLabel(aws?.status)}
                </span>
              </div>

              <h3>Amazon Web Services</h3>
              <p>
                {aws?.description || "Waiting for backend information."}
              </p>

              <div className="cloud-details">
                <span>Provider</span>
                <strong>AWS</strong>
              </div>

              <div className="cloud-details">
                <span>Integration</span>
                <strong>{statusLabel(aws?.status)}</strong>
              </div>
            </div>

            <div className="cloud-card">
              <div className="cloud-card-header">
                <div className="provider-icon azure-icon">Azure</div>

                <span className={`status-pill ${
                  azure?.status === "connected" ? "connected" : "pending"
                }`}>
                  {statusLabel(azure?.status)}
                </span>
              </div>

              <h3>Microsoft Azure</h3>
              <p>
                {azure?.description || "Waiting for backend information."}
              </p>

              <div className="cloud-details">
                <span>Provider</span>
                <strong>Azure</strong>
              </div>

              <div className="cloud-details">
                <span>Integration</span>
                <strong>{statusLabel(azure?.status)}</strong>
              </div>
            </div>

          </div>
        </section>

        {/* Deployment management */}
        <section id="deployment" className="content-section">

          <div className="section-heading">
            <div>
              <h2>Deployment Management</h2>
              <p>Deploy containerized applications using Docker</p>
            </div>

            <span className="status-pill connected">
              Docker Interface
            </span>
          </div>

          <div className="deployment-card">
            <h3>Deploy New Application</h3>

            <form onSubmit={handleDeploy}>
              <div className="form-grid">

                <div className="form-group">
                  <label>Deployment Provider</label>

                  <select
                    value={deploymentForm.provider}
                    onChange={(e) =>
                      setDeploymentForm({
                        ...deploymentForm,
                        provider: e.target.value,
                      })
                    }
                  >
                    <option value="docker">Local Docker</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Docker Image</label>

                  <input
                    required
                    value={deploymentForm.image}
                    onChange={(e) =>
                      setDeploymentForm({
                        ...deploymentForm,
                        image: e.target.value,
                      })
                    }
                    placeholder="cloud223-sample:1.0"
                  />
                </div>

                <div className="form-group">
                  <label>Container Name</label>

                  <input
                    required
                    value={deploymentForm.container_name}
                    onChange={(e) =>
                      setDeploymentForm({
                        ...deploymentForm,
                        container_name: e.target.value,
                      })
                    }
                    placeholder="my-container"
                  />
                </div>

                <div className="form-group">
                  <label>Host Port</label>

                  <input
                    type="number"
                    min="1024"
                    max="65535"
                    required
                    value={deploymentForm.host_port}
                    onChange={(e) =>
                      setDeploymentForm({
                        ...deploymentForm,
                        host_port: e.target.value,
                      })
                    }
                  />
                </div>

                <div className="form-group">
                  <label>Container Port</label>

                  <input
                    type="number"
                    min="1"
                    max="65535"
                    required
                    value={deploymentForm.container_port}
                    onChange={(e) =>
                      setDeploymentForm({
                        ...deploymentForm,
                        container_port: e.target.value,
                      })
                    }
                  />
                </div>

              </div>

              <button
                type="submit"
                className="deploy-button"
                disabled={deploymentLoading}
              >
                {deploymentLoading
                  ? "Deploying Application..."
                  : "Deploy Application"}
              </button>
            </form>

            {deploymentError && (
              <div className="error-message deployment-message">
                {deploymentError}
              </div>
            )}

            {deploymentResult && (
              <div className="deployment-success">
                <h3>Application Deployed Successfully!</h3>

                <div className="cloud-details">
                  <span>Container Name</span>
                  <strong>
                    {deploymentResult.deployment?.container_name}
                  </strong>
                </div>

                <div className="cloud-details">
                  <span>Provider</span>
                  <strong>
                    {deploymentResult.deployment?.provider}
                  </strong>
                </div>

                <div className="cloud-details">
                  <span>Status</span>
                  <strong>
                    {deploymentResult.deployment?.status}
                  </strong>
                </div>

                <div className="cloud-details">
                  <span>Application Endpoint</span>
                  <a
                    href={deploymentResult.deployment?.endpoint}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {deploymentResult.deployment?.endpoint}
                  </a>
                </div>
              </div>
            )}

          </div>
        </section>

        {/* Infrastructure comparison */}
        <section id="comparison" className="content-section">
          <div className="section-heading">
            <div>
              <h2>Infrastructure Comparison</h2>
              <p>
                Compare live resource and application information from Docker
                and Minikube Kubernetes.
              </p>
            </div>

            <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
              <button
                className="refresh-button"
                onClick={loadComparison}
                disabled={comparisonLoading}
              >
                {comparisonLoading ? "Loading..." : "↻ Refresh Comparison"}
              </button>
              <button
                className="deploy-button"
                onClick={downloadComparisonReport}
                disabled={reportLoading}
              >
                {reportLoading ? "Generating PDF..." : "↓ Download PDF Report"}
              </button>
            </div>
          </div>

          <div className="comparison-update">
            <span className="status-pill connected">
              Live Local Infrastructure Data
            </span>
            <span className="update-time">
              Last updated: {comparisonUpdated || "Waiting..."}
            </span>
          </div>

          {comparisonError && (
            <div className="error-message deployment-message">
              {comparisonError}
            </div>
          )}
          {reportError && (
            <div className="error-message deployment-message">
              {reportError}
            </div>
          )}

          {comparisonLoading && comparisonData.length === 0 && (
            <p style={{ color: "#8490a2", marginTop: "18px" }}>
              Loading infrastructure comparison...
            </p>
          )}

          {!comparisonLoading && !comparisonError && comparisonData.length === 0 && (
            <div className="feature-card">
              <div>
                <h3>No comparison data available</h3>
                <p>
                  The comparison API returned no infrastructure records.
                  Check that Docker and Minikube are available and try refreshing.
                </p>
              </div>
              <span className="status-pill pending">No Data</span>
            </div>
          )}

          {comparisonData.length > 0 && (
            <div className="comparison-grid">
              {comparisonData.map((item, index) => {
                const isDocker = item.provider === "local_docker";
                const isKubernetes = item.provider === "local_kubernetes";
                const isConnected = item.status === "available" ||
                  item.status === "connected";

                const details = isDocker
                  ? [
                      ["Total containers", item.total_containers],
                      ["Running containers", item.running_containers],
                      ["Stopped containers", item.stopped_containers],
                      ["Images in use", item.images_in_use],
                    ]
                  : isKubernetes
                    ? [
                        ["Total nodes", item.total_nodes],
                        ["Ready nodes", item.ready_nodes],
                        ["Application pods", item.total_application_pods],
                        ["Running pods", item.running_application_pods],
                      ]
                    : [
                        ["Integration mode", item.integration_mode],
                        ["Status", item.status],
                      ];

                const appMetrics = item.application_metrics || {};
                const appHealth = item.application_health || {};
                const latency = item.latency || {};

                return (
                  <div className="comparison-card" key={item.provider || index}>
                    <div className="comparison-card-header">
                      <div>
                        <span className="comparison-icon">
                          {isDocker ? "D" : isKubernetes ? "K8s" : "☁"}
                        </span>
                        <h3>
                          {item.display_name || item.provider || `Infrastructure ${index + 1}`}
                        </h3>
                      </div>
                      <span className={`status-pill ${isConnected ? "connected" : "pending"}`}>
                        {item.status || "Unknown"}
                      </span>
                    </div>

                    <div className="comparison-metrics">
                      {details.map(([label, value]) => (
                        <div key={label}>
                          <span>{label}</span>
                          <strong>
                            {value === null || value === undefined ? "—" : String(value)}
                          </strong>
                        </div>
                      ))}
                    </div>

                    {(isDocker || isKubernetes) && (
                      <>
                        <div className="comparison-details">
                          <h4>Application performance</h4>
                          {isDocker ? (
                            <>
                              <p>
                                CPU usage
                                <strong>
                                  {appMetrics.cpu_usage_percent !== undefined
                                    ? `${appMetrics.cpu_usage_percent}%`
                                    : "—"}
                                </strong>
                              </p>
                              <p>
                                Memory usage
                                <strong>{appMetrics.memory_usage || "—"}</strong>
                              </p>
                              <p>
                                Memory percentage
                                <strong>
                                  {appMetrics.memory_percent !== undefined
                                    ? `${appMetrics.memory_percent}%`
                                    : "—"}
                                </strong>
                              </p>
                              <p>
                                Network I/O
                                <strong>{appMetrics.network_io || "—"}</strong>
                              </p>
                              <p>
                                Block I/O
                                <strong>{appMetrics.block_io || "—"}</strong>
                              </p>
                              <p>
                                Process count
                                <strong>{appMetrics.process_count ?? "—"}</strong>
                              </p>
                            </>
                          ) : (
                            <>
                              <p>
                                Pod name
                                <strong>{appMetrics.pod_name || "—"}</strong>
                              </p>
                              <p>
                                CPU usage
                                <strong>{appMetrics.cpu_usage || "—"}</strong>
                              </p>
                              <p>
                                Memory usage
                                <strong>{appMetrics.memory_usage || "—"}</strong>
                              </p>
                              <p>
                                Metrics source
                                <strong>{appMetrics.metrics_source || "—"}</strong>
                              </p>
                            </>
                          )}
                        </div>

                        <div className="comparison-details">
                          <h4>Live Network Bandwidth</h4>
                          <p>
                            Incoming bandwidth (RX)
                            <strong>
                              {(
                                (comparisonNetworkRates[item.provider]?.received || 0) /
                                1024
                              ).toFixed(2)} KB/s
                            </strong>
                          </p>
                          <p>
                            Outgoing bandwidth (TX)
                            <strong>
                              {(
                                (comparisonNetworkRates[item.provider]?.transmitted || 0) /
                                1024
                              ).toFixed(2)} KB/s
                            </strong>
                          </p>
                          <p className="comparison-note">
                            Calculated from cumulative network counters; refreshes every 10 seconds.
                          </p>
                        </div>

                        <div className="comparison-details">
                          <h4>HTTP Latency</h4>
                          {latency.available ? (
                            <>
                              <p>
                                Average latency
                                <strong>
                                  {latency.average_ms !== undefined
                                    ? `${latency.average_ms} ms`
                                    : "—"}
                                </strong>
                              </p>
                              <p>
                                Minimum latency
                                <strong>
                                  {latency.minimum_ms !== undefined
                                    ? `${latency.minimum_ms} ms`
                                    : "—"}
                                </strong>
                              </p>
                              <p>
                                Maximum latency
                                <strong>
                                  {latency.maximum_ms !== undefined
                                    ? `${latency.maximum_ms} ms`
                                    : "—"}
                                </strong>
                              </p>
                              <p>
                                Successful samples
                                <strong>{latency.samples ?? "—"}</strong>
                              </p>
                              <p className="comparison-note">
                                Measured using local HTTP health-check requests.
                              </p>
                            </>
                          ) : (
                            <p className="comparison-note">
                              Latency unavailable
                              {latency.error ? `: ${latency.error}` : "."}
                            </p>
                          )}
                        </div>

                        <div className="comparison-details">
                          <h4>Application health</h4>
                          <p>
                            Status
                            <strong>{appHealth.status || "—"}</strong>
                          </p>
                          <p>
                            Running
                            <strong>
                              {appHealth.running === undefined
                                ? "—"
                                : appHealth.running ? "Yes" : "No"}
                            </strong>
                          </p>
                          {isDocker ? (
                            <>
                              <p>
                                Docker health check
                                <strong>{appHealth.health || "—"}</strong>
                              </p>
                              <p>
                                Started at
                                <strong>{appHealth.started_at || "—"}</strong>
                              </p>
                            </>
                          ) : (
                            <>
                              <p>
                                Ready containers
                                <strong>
                                  {appHealth.ready_containers ?? "—"} / {appHealth.total_containers ?? "—"}
                                </strong>
                              </p>
                              <p>
                                Pod restarts
                                <strong>{appHealth.restart_count ?? "—"}</strong>
                              </p>
                              <p>
                                Node
                                <strong>{appHealth.node_name || "—"}</strong>
                              </p>
                            </>
                          )}
                        </div>

                        {isKubernetes && Array.isArray(item.nodes) && (
                          <div className="comparison-details">
                            <h4>Kubernetes node information</h4>
                            {item.nodes.map((node) => (
                              <React.Fragment key={node.name}>
                                <p>
                                  Node
                                  <strong>{node.name}</strong>
                                </p>
                                <p>
                                  Kubernetes version
                                  <strong>{node.kubernetes_version || "—"}</strong>
                                </p>
                                <p>
                                  Operating system
                                  <strong>{node.operating_system || "—"}</strong>
                                </p>
                                <p>
                                  Container runtime
                                  <strong>{node.container_runtime || "—"}</strong>
                                </p>
                                <p>
                                  Architecture
                                  <strong>{node.architecture || "—"}</strong>
                                </p>
                              </React.Fragment>
                            ))}
                          </div>
                        )}

                        {/* Infrastructure storage information */}
                        <div className="comparison-details">
                          <h4>Storage Information</h4>

                          {isDocker && (
                            <>
                              {(item.storage || []).filter(
                                (storage) =>
                                  storage.container === "cloud223-storage-test"
                              ).map((storage) => (
                                <React.Fragment key={storage.container}>
                                  <p>
                                    Storage type
                                    <strong>
                                      Docker Named Volume
                                    </strong>
                                  </p>
                                  <p>
                                    Volume name
                                    <strong>
                                      {storage.mounts?.find(
                                        (mount) => mount.type === "volume"
                                      )?.name || "—"}
                                    </strong>
                                  </p>
                                  <p>
                                    Mount path
                                    <strong>
                                      {storage.mounts?.find(
                                        (mount) => mount.destination === "/data"
                                      )?.destination || "—"}
                                    </strong>
                                  </p>
                                  <p>
                                    Persistent storage
                                    <strong>
                                      {storage.persistent_storage ? "Yes" : "No"}
                                    </strong>
                                  </p>
                                </React.Fragment>
                              ))}

                              {!(item.storage || []).some(
                                (storage) =>
                                  storage.container === "cloud223-storage-test"
                              ) && (
                                <p>No CLOUD-223 Docker storage test container detected.</p>
                              )}
                            </>
                          )}

                          {isKubernetes && (
                            <>
                              <p>
                                Persistent storage
                                <strong>
                                  {item.storage?.persistent_storage ? "Yes" : "No"}
                                </strong>
                              </p>

                              {(item.storage?.persistent_volume_claims || []).map(
                                (pvc) => (
                                  <React.Fragment key={pvc.name}>
                                    <p>
                                      PVC name
                                      <strong>{pvc.name}</strong>
                                    </p>
                                    <p>
                                      PVC status
                                      <strong>{pvc.status}</strong>
                                    </p>
                                    <p>
                                      Requested capacity
                                      <strong>{pvc.requested_storage || "—"}</strong>
                                    </p>
                                    <p>
                                      Storage class
                                      <strong>{pvc.storage_class || "—"}</strong>
                                    </p>
                                    <p>
                                      Persistent volume
                                      <strong>{pvc.volume_name || "—"}</strong>
                                    </p>
                                  </React.Fragment>
                                )
                              )}

                              {(item.storage?.storage_classes || []).map(
                                (storageClass) => (
                                  <React.Fragment key={storageClass.name}>
                                    <p>
                                      Storage provisioner
                                      <strong>{storageClass.provisioner || "—"}</strong>
                                    </p>
                                  </React.Fragment>
                                )
                              )}

                              {(item.storage?.pod_volumes || []).map((pod) =>
                                (pod.volumes || [])
                                  .filter(
                                    (volume) =>
                                      volume.persistentVolumeClaim
                                  )
                                  .map((volume) => (
                                    <p key={`${pod.pod_name}-${volume.name}`}>
                                      Application volume
                                      <strong>
                                        {volume.persistentVolumeClaim.claimName}
                                      </strong>
                                    </p>
                                  ))
                              )}
                            </>
                          )}

                          {item.storage_error && (
                            <p className="comparison-note">
                              Storage detection: {item.storage_error}
                            </p>
                          )}
                        </div>
                      </>
                    )}

                    {!isDocker && !isKubernetes && (
                      <div className="comparison-details">
                        <h4>Provider information</h4>
                        <p>
                          Integration
                          <strong>{item.integration_mode || "—"}</strong>
                        </p>
                        <p>
                          Description
                          <strong>{item.description || "No live connection configured."}</strong>
                        </p>
                        <p className="comparison-note">
                          This provider is registered for future integration.
                          Its information is simulated; it is not live cloud data.
                        </p>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </section>


        {/* Docker Container Management */}
        <section id="containers" className="content-section">
          <div className="section-heading">
            <div>
              <h2>Container Management</h2>
              <p>View and manage Docker containers running on this machine</p>
            </div>
            <button
              className="refresh-button"
              onClick={loadContainers}
              disabled={containersLoading}
            >
              {containersLoading ? "Loading..." : "↻ Refresh Containers"}
            </button>
          </div>

          {containerMessage && (
            <div className="deployment-success" role="status">{containerMessage}</div>
          )}
          {containerError && (
            <div className="error-message deployment-message">{containerError}</div>
          )}

          <div className="deployment-card">
            <div style={{ display: "flex", justifyContent: "space-between", gap: "12px", flexWrap: "wrap" }}>
              <h3>Docker Containers ({containers.length})</h3>
              <span className="update-time">Auto refresh · 5 seconds</span>
            </div>

            {containers.length === 0 && !containersLoading ? (
              <p style={{ color: "#8490a2", marginTop: "18px" }}>
                No Docker containers were found.
              </p>
            ) : (
              <div style={{ overflowX: "auto", marginTop: "16px" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
                  <thead>
                    <tr>
                      {["Container", "Image", "Status", "Ports", "Actions"].map((heading) => (
                        <th key={heading} style={{ padding: "12px 10px", borderBottom: "1px solid #e8eef6", color: "#667085", fontSize: "13px" }}>
                          {heading}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {containers.map((container) => {
                      const running = container.state === "running" || container.status?.toLowerCase().startsWith("up");
                      const busy = containerAction.startsWith(`${container.container_name}:`);
                      return (
                        <tr key={container.container_id || container.container_name}>
                          <td style={{ padding: "14px 10px", borderBottom: "1px solid #eef2f7", fontWeight: 600 }}>
                            {container.container_name}
                            <div style={{ color: "#8490a2", fontSize: "11px", fontWeight: 400 }}>
                              {container.container_id}
                            </div>
                          </td>
                          <td style={{ padding: "14px 10px", borderBottom: "1px solid #eef2f7" }}>{container.image}</td>
                          <td style={{ padding: "14px 10px", borderBottom: "1px solid #eef2f7" }}>
                            <span className={`status-pill ${running ? "connected" : "pending"}`}>
                              {container.status}
                            </span>
                          </td>
                          <td style={{ padding: "14px 10px", borderBottom: "1px solid #eef2f7", fontSize: "12px" }}>
                            {container.ports || "—"}
                          </td>
                          <td style={{ padding: "14px 10px", borderBottom: "1px solid #eef2f7" }}>
                            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                              {running ? (
                                <button className="refresh-button" disabled={busy} onClick={() => manageContainer(container.container_name, "stop")}>
                                  {containerAction === `${container.container_name}:stop` ? "Stopping..." : "Stop"}
                                </button>
                              ) : (
                                <button className="refresh-button" disabled={busy} onClick={() => manageContainer(container.container_name, "restart")}>
                                  {containerAction === `${container.container_name}:restart` ? "Restarting..." : "Start"}
                                </button>
                              )}
                              <button className="refresh-button" disabled={busy || !running} onClick={() => manageContainer(container.container_name, "restart")}>
                                Restart
                              </button>
                              <button
                                className="refresh-button"
                                disabled={busy}
                                style={{ background: "#dc3545" }}
                                onClick={() => manageContainer(container.container_name, "delete")}
                              >
                                {containerAction === `${container.container_name}:delete` ? "Deleting..." : "Delete"}
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>

        {/* Live Monitoring Dashboard */}
        <section id="monitoring" className="content-section">

          <div className="section-heading">
            <div>
              <h2>Live Application Monitoring</h2>
              <p>Actual Docker container performance and health metrics</p>
            </div>

            <span className="status-pill connected">
              Auto Refresh · 5 seconds
            </span>
          </div>

          <div className="deployment-card">

            <div className="form-group" style={{ maxWidth: "420px" }}>
              <label>Select Container to Monitor</label>

              <input
                value={monitoredContainer}
                onChange={(e) => setMonitoredContainer(e.target.value)}
                placeholder="Enter Docker container name"
              />
            </div>

            <div style={{
              display: "flex",
              gap: "12px",
              alignItems: "center",
              flexWrap: "wrap",
              marginTop: "18px"
            }}>
              <button
                className="deploy-button"
                onClick={loadMonitoring}
                disabled={monitoringLoading}
              >
                {monitoringLoading ? "Loading..." : "↻ Refresh Metrics"}
              </button>

              <span className="update-time">
                Last updated: {monitoringUpdated || "Waiting..."}
              </span>
            </div>

            {monitoringError && (
              <div className="error-message deployment-message">
                {monitoringError}
              </div>
            )}

            {metrics && containerHealth && (
              <>
                <div style={{
                  marginTop: "25px",
                  marginBottom: "20px",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "12px"
                }}>
                  <div>
                    <h3 style={{ marginBottom: "5px" }}>
                      {metrics.container_name}
                    </h3>
                    <small style={{ color: "#8490a2" }}>
                      Container ID: {metrics.container_id}
                    </small>
                  </div>

                  <span className={`status-pill ${
                    containerHealth.running ? "connected" : "pending"
                  }`}>
                    {containerHealth.status}
                  </span>
                </div>

                <div className="stats-grid">

                  <div className="stat-card">
                    <span className="stat-icon blue">CPU</span>
                    <p>CPU Usage</p>
                    <h3>{metrics.cpu_usage_percent}%</h3>
                    <div style={{
                      height: "7px",
                      background: "#e8eef6",
                      borderRadius: "10px",
                      overflow: "hidden",
                      marginTop: "12px"
                    }}>
                      <div style={{
                        width: `${metricBar(metrics.cpu_usage_percent)}%`,
                        height: "100%",
                        background: "#3778ed",
                        borderRadius: "10px"
                      }} />
                    </div>
                  </div>

                  <div className="stat-card">
                    <span className="stat-icon green">RAM</span>
                    <p>Memory Usage</p>
                    <h3>{metrics.memory_percent}%</h3>
                    <small>{metrics.memory_usage}</small>
                    <div style={{
                      height: "7px",
                      background: "#e8eef6",
                      borderRadius: "10px",
                      overflow: "hidden",
                      marginTop: "12px"
                    }}>
                      <div style={{
                        width: `${metricBar(metrics.memory_percent)}%`,
                        height: "100%",
                        background: "#169e67",
                        borderRadius: "10px"
                      }} />
                    </div>
                  </div>

                  <div className="stat-card">
                    <span className="stat-icon purple">NET</span>
                    <p>Network I/O</p>
                    <h3 style={{ fontSize: "16px" }}>
                      {metrics.network_io}
                    </h3>
                    <small>Received / Transmitted</small>
                  </div>


                  <div className="stat-card">
                    <span className="stat-icon blue">RX</span>
                    <p>Network Received</p>
                    <h3>
                        {(networkRates.received / 1024).toFixed(2)} KB/s
                    </h3>
                    <small>Incoming bandwidth</small>
                  </div>

                  <div className="stat-card">
                    <span className="stat-icon green">TX</span>
                    <p>Network Transmitted</p>
                    <h3>
                       {(networkRates.transmitted / 1024).toFixed(2)} KB/s
                    </h3>
                    <small>Outgoing bandwidth</small>
                  </div>

                  <div className="stat-card">
                    <span className="stat-icon orange">DISK</span>
                    <p>Block I/O</p>
                    <h3 style={{ fontSize: "16px" }}>
                      {metrics.block_io}
                    </h3>
                    <small>Read / Write</small>
                  </div>

                </div>

                <div className="cloud-card" style={{ marginTop: "20px" }}>
                  <h3>Container Health Details</h3>

                  <div className="cloud-details">
                    <span>Container status</span>
                    <strong>{containerHealth.status}</strong>
                  </div>

                  <div className="cloud-details">
                    <span>Running</span>
                    <strong>{containerHealth.running ? "Yes" : "No"}</strong>
                  </div>

                  <div className="cloud-details">
                    <span>Docker health check</span>
                    <strong>{containerHealth.health}</strong>
                  </div>

                  <div className="cloud-details">
                    <span>Process count</span>
                    <strong>{metrics.process_count}</strong>
                  </div>

                  <div className="cloud-details">
                    <span>Started at</span>
                    <strong>{containerHealth.started_at}</strong>
                  </div>

                </div>
              </>
            )}

            {!metrics && !monitoringError && (
              <p style={{ marginTop: "25px", color: "#8490a2" }}>
                Waiting for monitoring data...
              </p>
            )}

          </div>
        </section>

        <footer className="footer">
          CLOUD-223 · Application Platform Abstraction Over Heterogeneous Cloud Infrastructure
        </footer>

      </main>
    </div>
  );
}

export default App;
