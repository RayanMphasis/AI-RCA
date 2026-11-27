window.API_URL = window.API_URL || "http://127.0.0.1:8000";

let logTrendChart = null;
let serviceChart = null;
let errorMessagesChart = null;

async function fetchAPI(endpoint) {
    const response = await fetch(`${window.API_URL}${endpoint}`);

    if (!response.ok) {
        throw new Error(`${endpoint} failed: HTTP ${response.status}`);
    }

    return await response.json();
}

function getLogs(payload) {
    return payload?.data?.logs || [];
}

// 1. Dashboard KPI cards
async function loadDashboardSummary() {
    try {
        const payload =
            await fetchAPI("/dashboard");

        const data =
            payload.data || {};

        const summary =
            data.summary || {};

        const logs =
            data.logs || [];

        const warningCount =
            logs.filter(
                log =>
                    ["WARNING", "HIGH"].includes(
                        String(
                            log.severity || ""
                        ).toUpperCase()
                    )
            ).length;

        const errorCount =
            logs.filter(
                log =>
                    ["ERROR", "CRITICAL"].includes(
                        String(
                            log.severity || ""
                        ).toUpperCase()
                    )
            ).length;

        document.getElementById(
            "totalLogs"
        ).textContent =
            summary.total_logs ??
            logs.length ??
            0;

        document.getElementById(
            "totalErrors"
        ).textContent =
            errorCount;

        document.getElementById(
            "totalWarnings"
        ).textContent =
            warningCount;

        document.getElementById(
            "totalFindings"
        ).textContent =
            summary.total_reports ?? 0;

        document.getElementById(
            "lastUpdated"
        ).textContent =
            "Last updated: " +
            new Date().toLocaleTimeString();

        renderRCA(
            data.reports || []
        );

        console.log(
            "Warnings:",
            warningCount
        );

        console.log(
            "Errors:",
            errorCount
        );

    }
    catch (error) {
        console.error(
            "Dashboard summary error:",
            error
        );
    }
}

// 2. Log Level Trend
async function loadLogTrend() {
    try {
        const payload = await fetchAPI("/log-summary");
        const data = payload.data || {};

        const canvas = document.getElementById("logTrendChart");

        if (!canvas) {
            throw new Error("logTrendChart canvas not found");
        }

        const values = [
            data.error_count || 0,
            data.warning_count || 0,
            data.info_count || 0
        ];

        if (logTrendChart) {
            logTrendChart.destroy();
        }

        logTrendChart = new Chart(canvas, {
            type: "bar",
            data: {
                labels: ["Error", "Warning", "Info"],
                datasets: [{
                    label: "Number of Logs",
                    data: values,
                    backgroundColor: [
                        "#ef4444",
                        "#f59e0b",
                        "#3b82f6"
                    ],
                    borderRadius: 7
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });

    } catch (error) {
        console.error("Log trend error:", error);
    }
}

// 3. Logs by Service
async function loadServiceDistribution() {
    try {
        const payload = await fetchAPI("/logs");
        const logs = getLogs(payload);

console.log("Service Distribution Logs:", logs.length);
console.log("Sample Log:", logs[0]);

        const counts = {};

        logs.forEach(log => {
            const service =
                log.service_name || "Unknown Service";

            counts[service] = (counts[service] || 0) + 1;
        });

        const labels = Object.keys(counts);
        const values = Object.values(counts);

        const canvas = document.getElementById("serviceChart");

        if (!canvas) {
            throw new Error("serviceChart canvas not found");
        }

        if (serviceChart) {
            serviceChart.destroy();
        }

        serviceChart = new Chart(canvas, {
            type: "doughnut",
            data: {
                labels,
                datasets: [{
                    data: values,
                    backgroundColor: [
                        "#6366f1",
                        "#06b6d4",
                        "#f59e0b",
                        "#ef4444",
                        "#10b981",
                        "#a855f7",
                        "#ec4899"
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                }
            }
        });

        document.getElementById("serviceLogCount").textContent =
            values.reduce((sum, value) => sum + value, 0);

        const legend = document.getElementById("serviceLegend");

        legend.innerHTML = "";

        labels.forEach((label, index) => {
            const item = document.createElement("div");
            item.className = "service-legend-item";

            const name = document.createElement("span");
            name.textContent = label;

            const count = document.createElement("strong");
            count.textContent = values[index];

            item.append(name, count);
            legend.appendChild(item);
        });

    } catch (error) {
        console.error("Service distribution error:", error);
        document.getElementById("serviceLegend").textContent =
            "Unable to load service distribution.";
    }
}

// 4. System Status
async function loadSystemStatus() {
    try {
        const status = await fetchAPI("/status");

        const healthText =
            document.getElementById("systemHealthText");

        const services = [
            ["System", status.system],
            ["RCA Engine", status.rca_engine],
            ["Database", status.database],
            ["Log Monitoring", status.log_monitoring]
        ];

        const allActive =
            status.system === "running" &&
            status.rca_engine === "active" &&
            status.log_monitoring === "active";

        healthText.textContent =
            allActive ? "System healthy" : "System attention required";

        const container =
            document.getElementById("serviceStatusList");

        container.innerHTML = "";

        services.forEach(([name, value]) => {
            const active =
                ["running", "active"].includes(
                    String(value).toLowerCase()
                );

            const item = document.createElement("div");
            item.className = "service-status-item";

            const serviceName = document.createElement("span");
            serviceName.textContent = name;

            const indicator = document.createElement("span");
            indicator.className =
                active ? "status-active" : "status-inactive";

            indicator.textContent =
                String(value || "Unknown");

            item.append(serviceName, indicator);
            container.appendChild(item);
        });

    } catch (error) {
        console.error("System status error:", error);

        document.getElementById("systemHealthText").textContent =
            "System status unavailable";

        document.getElementById("serviceStatusList").textContent =
            "Unable to retrieve service health.";
    }
}

// 5. Recent Logs
async function loadRecentLogs() {
    try {
        const payload = await fetchAPI("/logs");
        const logs = getLogs(payload);

        const tbody =
            document.getElementById("recentLogsBody");

        tbody.innerHTML = "";

        logs.slice(0, 8).forEach(log => {
            const row = document.createElement("tr");

            const values = [
                log.timestamp
                    ? new Date(log.timestamp).toLocaleString()
                    : "--",
                log.severity || "--",
                log.service_name || "--",
                log.message || "--"
            ];

            values.forEach(value => {
                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);
            });

            tbody.appendChild(row);
        });

        if (!logs.length) {
            tbody.innerHTML =
                '<tr><td colspan="4">No logs available.</td></tr>';
        }

    } catch (error) {
        console.error("Recent logs error:", error);
    }
}

// 6. RCA Findings
function renderRCA(reports) {
    const list = document.getElementById("rcaList");
    if (!list) return;

    list.innerHTML = "";

    reports.slice(0, 5).forEach(report => {
        const item = document.createElement("li");

        const title = document.createElement("strong");
        title.textContent = report.root_cause || "Root cause unavailable";

        const details = document.createElement("p");
        details.textContent =
            `${report.severity || "Unknown"} · ${report.model_name || "RCA"}`;

        item.append(title, details);
        list.appendChild(item);
    });

    if (!reports.length) {
        list.textContent = "No RCA findings available.";
    }

    const latest = reports[0];

    if (latest) {
        document.getElementById("dashboardRootCause").textContent =
            latest.root_cause || "Not available";

        document.getElementById("dashboardRecommendation").textContent =
            latest.recommendation || "No recommendation available";

        const confidence =
            Number(latest.confidence_score || 0) * 100;

        document.getElementById("dashboardConfidence").textContent =
            `${confidence.toFixed(0)}%`;

        document.getElementById("dashboardConfidenceFill").style.width =
            `${Math.min(100, Math.max(0, confidence))}%`;

        document.getElementById("dashboardModelName").textContent =
            latest.model_name || "Model not recorded";
    }
}

// 7. Refresh everything
async function refreshDashboard() {
    const button = document.getElementById("refreshDashboard");

    if (button) {
        button.disabled = true;
    }

    try {
        await Promise.all([
    loadDashboardSummary(),
    loadLogTrend(),
    loadServiceDistribution(),
    loadRecentLogs()
]);
        
    }
    catch (error) {
        console.error(
            "Dashboard refresh error:",
            error
        );
    }
    finally {
        if (button) {
            button.disabled = false;
        }
    }
}
document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("refreshDashboard")
        ?.addEventListener("click", refreshDashboard);

    refreshDashboard();
});