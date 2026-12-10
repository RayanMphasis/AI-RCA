
/*
 * AI-RCA - Main Dashboard JavaScript
 * Backend: FastAPI
 * API: http://127.0.0.1:8000
 */

window.API_URL = window.API_URL || "http://127.0.0.1:8000";

let logTrendChart = null;
let serviceChart = null;
let errorMessagesChart = null;
let dashboardLogs = [];


// --------------------------------------------------
// API HELPER
// --------------------------------------------------

async function fetchAPI(endpoint) {
    const response = await fetch(`${window.API_URL}${endpoint}`, {
        method: "GET",
        headers: {
            Accept: "application/json"
        }
    });

    if (!response.ok) {
        throw new Error(`${endpoint} failed: HTTP ${response.status}`);
    }

    return await response.json();
}


// --------------------------------------------------
// SAFE DOM HELPERS
// --------------------------------------------------

function setText(id, value) {
    const element = document.getElementById(id);

    if (element) {
        element.textContent = value ?? "--";
    }
}

function getElement(id) {
    return document.getElementById(id);
}

function getPayloadData(payload) {
    return payload?.data || payload || {};
}


// --------------------------------------------------
// LOG HELPERS
// --------------------------------------------------

function severityBucket(severity) {
    const value = String(severity || "").toUpperCase();

    if (["ERROR", "CRITICAL", "HIGH"].includes(value)) {
        return "error";
    }

    if (["WARNING", "MEDIUM", "LOW", "WARN"].includes(value)) {
        return "warning";
    }

    if (value === "INFO") {
        return "info";
    }

    return null;
}

function countBySeverity(logs, bucket) {
    return logs.filter(
        log => severityBucket(log.severity) === bucket
    ).length;
}

function getLogs(payload) {
    const data = getPayloadData(payload);

    if (Array.isArray(data.logs)) {
        return data.logs;
    }

    if (Array.isArray(payload?.logs)) {
        return payload.logs;
    }

    return [];
}


// --------------------------------------------------
// 1. DASHBOARD KPI CARDS
// --------------------------------------------------

async function loadDashboardSummary() {
    try {
        const payload = await fetchAPI("/dashboard");
        const data = getPayloadData(payload);

        const summary = data.summary || {};
        const logSeverity = data.log_severity || {};

        setText("totalLogs", summary.total_logs ?? 0);

        setText(
            "totalErrors",
            (logSeverity.error || 0) +
            (logSeverity.critical || 0)
        );

        setText(
            "totalWarnings",
            logSeverity.warning || 0
        );

        setText(
            "totalFindings",
            summary.total_reports ?? 0
        );

        dashboardLogs = Array.isArray(data.logs)
            ? data.logs
            : [];

        setText(
            "lastUpdated",
            "Last updated: " + new Date().toLocaleTimeString()
        );

        renderRCA(
            Array.isArray(data.reports) ? data.reports : []
        );

        await loadLogFrequencyBanner();

        return data;

    } catch (error) {
        console.error("Dashboard summary error:", error);
        return null;
    }
}


// --------------------------------------------------
// 2. LOG FREQUENCY
// --------------------------------------------------

async function loadLogFrequencyBanner() {
    try {
        const analytics = await fetchAPI("/analytics/log-frequency");

        const todayLogsElement = getElement("todayLogs");
        const infoElement = getElement("logFrequencyInfo");
        const bannerElement = getElement("logFrequencyBanner");

        if (todayLogsElement) {
            todayLogsElement.textContent =
                analytics.today_logs ?? 0;
        }

        if (infoElement) {
            infoElement.textContent =
                `Last Hour: ${analytics.last_hour_logs ?? 0} | Peak Hour: ${analytics.peak_hour ?? "--"}:00 Hrs`;
        }

        if (bannerElement) {
            bannerElement.textContent =
                `📊 Today: ${analytics.today_logs ?? 0} logs | Last Hour: ${analytics.last_hour_logs ?? 0} | Peak Hour: ${analytics.peak_hour ?? "--"}:00`;
        }

    } catch (error) {
        console.error("Log frequency error:", error);
    }
}


// --------------------------------------------------
// 3. LOG LEVEL TREND
// --------------------------------------------------

async function loadLogTrend() {
    const canvas = getElement("logTrendChart");

    if (!canvas || typeof Chart === "undefined") {
        return;
    }

    try {
        let values = [0, 0, 0];

        // Use the supported dashboard endpoint first.
        const dashboardPayload = await fetchAPI("/dashboard");
        const dashboardData = getPayloadData(dashboardPayload);
        const counts = dashboardData.log_severity || {};

        values = [
            counts.error || counts.critical || 0,
            counts.warning || 0,
            counts.info || 0
        ];

        if (values.every(value => value === 0)) {
            const logsPayload = await fetchAPI("/logs");
            const logs = getLogs(logsPayload);

            if (logs.length) {
                values = [
                    countBySeverity(logs, "error"),
                    countBySeverity(logs, "warning"),
                    countBySeverity(logs, "info")
                ];
            } else if (dashboardLogs.length) {
                values = [
                    countBySeverity(dashboardLogs, "error"),
                    countBySeverity(dashboardLogs, "warning"),
                    countBySeverity(dashboardLogs, "info")
                ];
            }
        }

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
                    legend: {
                        display: false
                    }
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


// --------------------------------------------------
// 4. LOGS BY SERVICE
// --------------------------------------------------

async function loadServiceDistribution() {
    const canvas = getElement("serviceChart");

    if (!canvas || typeof Chart === "undefined") {
        return;
    }

    try {
        const payload = await fetchAPI("/logs");

        let logs = getLogs(payload);

        if (!logs.length) {
            logs = dashboardLogs;
        }

        const counts = {};

        logs.forEach(log => {
            const service = log.service_name || "Unknown Service";

            counts[service] = (counts[service] || 0) + 1;
        });

        const labels = Object.keys(counts);
        const values = Object.values(counts);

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
                    legend: {
                        display: false
                    }
                }
            }
        });

        setText(
            "serviceLogCount",
            values.reduce((sum, value) => sum + value, 0)
        );

        const legend = getElement("serviceLegend");

        if (legend) {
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
        }

    } catch (error) {
        console.error("Service distribution error:", error);

        const legend = getElement("serviceLegend");

        if (legend) {
            legend.textContent =
                "Unable to load service distribution.";
        }
    }
}


// --------------------------------------------------
// 5. SYSTEM STATUS
// --------------------------------------------------

async function loadSystemStatus() {
    const healthText = getElement("systemHealthText");
    const container = getElement("serviceStatusList");

    if (!healthText && !container) {
        return;
    }

    try {
        // Backend route is /status, not /system/status.
        const status = await fetchAPI("/status");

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

        if (healthText) {
            healthText.textContent = allActive
                ? "System healthy"
                : "System attention required";
        }

        if (!container) {
            return;
        }

        container.innerHTML = "";

        services.forEach(([name, value]) => {
            const active = ["running", "active"].includes(
                String(value || "").toLowerCase()
            );

            const item = document.createElement("div");
            item.className = "service-status-item";

            const serviceName = document.createElement("span");
            serviceName.textContent = name;

            const indicator = document.createElement("span");

            indicator.className = active
                ? "status-active"
                : "status-inactive";

            indicator.textContent = String(value || "Unknown");

            item.append(serviceName, indicator);
            container.appendChild(item);
        });

    } catch (error) {
        console.error("System status error:", error);

        if (healthText) {
            healthText.textContent = "System status unavailable";
        }

        if (container) {
            container.textContent =
                "Unable to retrieve service health.";
        }
    }
}


// --------------------------------------------------
// 6. TOP ERROR MESSAGES
// --------------------------------------------------

async function loadErrorMessages() {
    const canvas = getElement("errorMessagesChart");

    if (!canvas || typeof Chart === "undefined") {
        return;
    }

    try {
        const payload = await fetchAPI("/logs");

        let logs = getLogs(payload);

        if (!logs.length) {
            logs = dashboardLogs;
        }

        const counts = {};

        logs.forEach(log => {
            if (severityBucket(log.severity) === "error") {
                const message = log.message || "Unknown error";

                counts[message] = (counts[message] || 0) + 1;
            }
        });

        const sorted = Object.entries(counts)
            .sort((a, b) => b[1] - a[1])
            .slice(0, 6);

        const labels = sorted.map(item => item[0]);
        const values = sorted.map(item => item[1]);

        if (errorMessagesChart) {
            errorMessagesChart.destroy();
        }

        if (!labels.length) {
            const parent = canvas.parentElement;

            if (parent) {
                parent.innerHTML =
                    "<p style='color:var(--muted);padding:20px;'>No error messages found.</p>";
            }

            return;
        }

        errorMessagesChart = new Chart(canvas, {
            type: "bar",
            data: {
                labels,
                datasets: [{
                    label: "Occurrences",
                    data: values,
                    backgroundColor: "#ef4444",
                    borderRadius: 6
                }]
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    x: {
                        beginAtZero: true
                    }
                }
            }
        });

    } catch (error) {
        console.error("Error messages chart error:", error);
    }
}


// --------------------------------------------------
// 7. RECENT LOGS
// --------------------------------------------------

async function loadRecentLogs() {
    const tbody = getElement("recentLogsBody");

    if (!tbody) {
        return;
    }

    try {
        const payload = await fetchAPI("/logs");

        let logs = getLogs(payload);

        if (!logs.length) {
            logs = dashboardLogs;
        }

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


// --------------------------------------------------
// 8. RCA FINDINGS
// --------------------------------------------------

function renderRCA(reports) {
    const list = getElement("rcaList");

    if (!list) {
        return;
    }

    list.innerHTML = "";

    reports.slice(0, 5).forEach(report => {
        const item = document.createElement("li");

        const title = document.createElement("strong");

        title.textContent =
            report.root_cause || "Root cause unavailable";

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

    if (!latest) {
        return;
    }

    setText(
        "dashboardRootCause",
        latest.root_cause || "Not available"
    );

    const recommendationElement =
        getElement("dashboardRecommendation");

    if (recommendationElement) {
        if (
            latest.recommendation &&
            typeof window.renderRecommendation === "function"
        ) {
            window.renderRecommendation(
                recommendationElement,
                latest.recommendation
            );
        } else {
            recommendationElement.textContent =
                latest.recommendation ||
                "No recommendation available";
        }
    }

    const confidence =
        Number(latest.confidence_score || 0) * 100;

    setText(
        "dashboardConfidence",
        `${confidence.toFixed(0)}%`
    );

    const fill = getElement("dashboardConfidenceFill");

    if (fill) {
        fill.style.width =
            `${Math.min(100, Math.max(0, confidence))}%`;
    }

    setText(
        "dashboardModelName",
        latest.model_name || "Model not recorded"
    );
}


// --------------------------------------------------
// 9. REFRESH DASHBOARD
// --------------------------------------------------

async function refreshDashboard() {
    const button = getElement("refreshDashboard");

    if (button) {
        button.disabled = true;
    }

    try {
        await Promise.all([
            loadDashboardSummary(),
            loadLogTrend(),
            loadServiceDistribution(),
            loadErrorMessages(),
            loadSystemStatus(),
            loadRecentLogs()
        ]);

    } finally {
        if (button) {
            button.disabled = false;
        }
    }
}


// --------------------------------------------------
// 10. AI INCIDENT INTELLIGENCE
// --------------------------------------------------

async function loadAIIncidentIntelligence() {
    const severityElement = getElement("aiSeverity");
    const serviceElement = getElement("aiService");
    const issueElement = getElement("aiIssue");

    if (!severityElement && !serviceElement && !issueElement) {
        return;
    }

    try {
        // Try the latest-error endpoint first.
        let data;

        try {
            data = await fetchAPI("/logs/latest-error");
        } catch (error) {
            console.warn(
                "Latest error endpoint unavailable. Using logs fallback."
            );

            const payload = await fetchAPI("/logs");
            const logs = getLogs(payload);

            const latestError = logs.find(log =>
                ["ERROR", "CRITICAL", "HIGH"].includes(
                    String(log.severity || "").toUpperCase()
                )
            );

            if (!latestError) {
                setText("aiSeverity", "--");
                setText("aiService", "--");
                setText("aiIssue", "No recent error found.");
                setText("aiSource", "--");
                setText("aiSimilarity", "--");
                setText("aiRecommendation", "--");
                return;
            }

            data = latestError;
        }

        data = getPayloadData(data);

        setText("aiSeverity", data.severity || "--");
        setText("aiService", data.service_name || "--");
        setText("aiIssue", data.message || "--");

        setText(
            "aiSource",
            data.status_message
                ? "Existing RCA Found"
                : (data.source || "NEW")
        );

        setText(
            "aiSimilarity",
            data.similarity_score != null
                ? `${Math.round(Number(data.similarity_score))}%`
                : "Direct Match"
        );

        setText(
            "aiRecommendation",
            data.recommendation || "--"
        );

    } catch (error) {
        console.error(
            "AI Intelligence panel error:",
            error
        );
    }
}


// --------------------------------------------------
// 11. INITIALIZE DASHBOARD
// --------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
    const refreshButton = getElement("refreshDashboard");

    if (refreshButton) {
        refreshButton.addEventListener(
            "click",
            refreshDashboard
        );
    }

    /*
     * Only initialize dashboard widgets when dashboard
     * elements exist. This prevents unnecessary API calls
     * from alerts.html, logs.html and other pages.
     */

    const isDashboardPage = Boolean(
        getElement("totalLogs") ||
        getElement("logTrendChart") ||
        getElement("serviceChart") ||
        getElement("recentLogsBody") ||
        getElement("refreshDashboard")
    );

    if (!isDashboardPage) {
        return;
    }

    refreshDashboard();

    loadAIIncidentIntelligence();

});
