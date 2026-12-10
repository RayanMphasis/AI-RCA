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

    if (window.dashboardSelectedIncidentId != null) return;

    const latest = reports[0];

    if (!latest) return;
    renderRCAReport(latest);
}

function renderRCAReport(report) {
    setText("dashboardRootCause", report.root_cause || "Not available");

    const recEl = getElement("dashboardRecommendation");

    if (recEl) {
        if (report.recommendation && typeof window.renderRecommendation === "function") {
            window.renderRecommendation(recEl, report.recommendation);
        } else {
            recEl.textContent = report.recommendation || "No recommendation available";
        }
    }

    const confidence = Number(report.confidence_score || 0) * 100;

    setText("dashboardConfidence", `${confidence.toFixed(0)}%`);

    const fill = getElement("dashboardConfidenceFill");

    if (fill) {
        fill.style.width = `${Math.min(100, Math.max(0, confidence))}%`;
    }

    setText("dashboardModelName", report.model_name || "Model not recorded");
}

// --------------------------------------------------
// INCIDENT-ID PICKER
// --------------------------------------------------

window.dashboardSelectedIncidentId = window.dashboardSelectedIncidentId ?? null;

let pickerIncidents = [];
let pickerRenderKey = "";
let pickerLoadingIncidentId = null;
let rcaRequestToken = 0;

function incidentSeverityBucket(severity) {
    const s = String(severity || "").toUpperCase();

    if (["CRITICAL", "HIGH", "ERROR"].includes(s)) return "error";
    if (["MEDIUM", "WARNING"].includes(s)) return "warning";

    return "info";
}

function isIncidentOpen(incident) {
    return String(incident.status || "").toUpperCase() !== "RESOLVED";
}

async function loadIncidentPicker() {
    const list = getElement("incidentIdList");

    if (!list) return;

    try {
        const payload = await fetchAPI("/incidents");
        const data = payload?.data || payload || {};

        const incidents = Array.isArray(data.incidents)
            ? data.incidents
            : Array.isArray(data) ? data : [];

        pickerIncidents = incidents
            .filter(incident => incident.id != null)
            .sort((a, b) => Number(b.id) - Number(a.id));

        renderIncidentPicker();

    } catch (error) {
        console.error("Incident picker error:", error);

        if (list && !pickerIncidents.length) {
            list.innerHTML =
                '<span class="log-id-empty">Unable to load incidents.</span>';
        }
    }
}

function renderIncidentPicker(force = false) {
    const list = getElement("incidentIdList");

    if (!list) return;

    const openOnly =
        getElement("incidentPickerOpenOnly")?.checked || false;

    const incidents = openOnly
        ? pickerIncidents.filter(isIncidentOpen)
        : pickerIncidents;

    const key = [
        openOnly,
        window.dashboardSelectedIncidentId,
        pickerLoadingIncidentId,
        incidents.map(i => `${i.id}:${i.severity}:${i.status}`).join(",")
    ].join("|");

    if (!force && key === pickerRenderKey) return;

    pickerRenderKey = key;
    list.innerHTML = "";

    if (!incidents.length) {
        list.innerHTML = `<span class="log-id-empty">${
            openOnly ? "No open incidents." : "No incidents available."
        }</span>`;

        return;
    }

    incidents.forEach(incident => {
        const chip = document.createElement("button");

        chip.type = "button";
        chip.className =
            `log-id-chip sev-${incidentSeverityBucket(incident.severity)}`;

        chip.setAttribute("role", "option");

        const selected =
            String(incident.id) === String(window.dashboardSelectedIncidentId);

        chip.setAttribute("aria-selected", String(selected));

        if (selected) chip.classList.add("selected");

        if (String(incident.id) === String(pickerLoadingIncidentId)) {
            chip.classList.add("loading");
        }

        chip.title =
            `${incident.severity || "Unknown"} · ${incident.status || "UNKNOWN"} · ` +
            `${incident.service || incident.service_name || "Unknown service"}\n` +
            `${incident.root_cause || ""}`;

        const dot = document.createElement("span");
        dot.className = "log-id-dot";

        const label = document.createElement("span");
        label.textContent = `#${incident.id}`;

        chip.append(dot, label);

        chip.addEventListener("click", () => {
            analyzeIncidentFromPicker(incident);
        });

        list.appendChild(chip);
    });
}

function showSelectedIncidentHeader(incident) {
    const severityEl = getElement("incidentSeverity");

    if (severityEl) {
        severityEl.className =
            `severity ${incidentSeverityBucket(incident.severity)}`;

        severityEl.textContent =
            `${String(incident.severity || "INCIDENT").toUpperCase()} · ` +
            `${String(incident.status || "").toUpperCase()}`;
    }

    const title = getElement("incidentTitle");

    if (title) {
        title.textContent =
            `Incident #${incident.id} · ${incident.service || incident.service_name || "Unknown service"}`;
    }

    const description = getElement("incidentDescription");

    if (description) {
        const raw = String(incident.created_at || "");

        const when = raw
            ? new Date(/(Z|[+-]\d\d:\d\d)$/i.test(raw) ? raw : `${raw}Z`).toLocaleString()
            : "";

        description.textContent =
            `${incident.root_cause || "No description recorded."}` +
            `${when ? ` (opened ${when})` : ""}`;
    }
}

function showRCAMessage(rootCauseText, recommendationText) {
    setText("dashboardRootCause", rootCauseText);
    setText("dashboardRecommendation", recommendationText);
    setText("dashboardConfidence", "--");

    const fill = getElement("dashboardConfidenceFill");

    if (fill) {
        fill.style.width = "0%";
    }

    setText("dashboardModelName", "");
}

async function analyzeIncidentFromPicker(incident) {
    const token = ++rcaRequestToken;

    window.dashboardSelectedIncidentId = incident.id;
    pickerLoadingIncidentId = incident.id;

    renderIncidentPicker();

    showSelectedIncidentHeader(incident);

    showRCAMessage(
        `Generating root cause analysis for incident #${incident.id}...`,
        "Analyzing the incident and its linked logs. Please wait."
    );

    try {
        const response = await fetch(
            `${window.API_URL}/incidents/${encodeURIComponent(incident.id)}/analyze`,
            {
                method: "POST",
                headers: {
                    Accept: "application/json"
                }
            }
        );

        const payload = await response.json().catch(() => ({}));

        if (!response.ok) {
            throw new Error(payload.detail || `HTTP ${response.status}`);
        }

        if (token !== rcaRequestToken) return;

        const result = payload?.data || {};
        const report = result.report;

        if (!report) {
            throw new Error("The server returned no report.");
        }

        renderRCAReport(report);

        const details = [
            report.model_name || "Model not recorded"
        ];

        if (result.analysis_source) {
            details.push(result.analysis_source);
        }

        if (result.logs_analyzed != null) {
            details.push(
                `${result.logs_analyzed} linked log${result.logs_analyzed === 1 ? "" : "s"}`
            );
        }

        setText("dashboardModelName", details.join(" · "));

    } catch (error) {
        if (token !== rcaRequestToken) return;

        console.error(
            `RCA generation failed for incident ${incident.id}:`,
            error
        );

        showRCAMessage(
            `Could not generate an RCA for incident #${incident.id}.`,
            `${error.message}. Click the incident ID again to retry.`
        );

    } finally {
        if (token === rcaRequestToken) {
            pickerLoadingIncidentId = null;
            renderIncidentPicker();
        }
    }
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
            loadRecentLogs(),
            loadLogFrequencyBanner(),
            loadIncidentPicker()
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
// REAL-TIME DASHBOARD UPDATES
// --------------------------------------------------

const DASHBOARD_REFRESH_MS = 15000;
const AI_PANEL_REFRESH_MS = 60000;
const CLOCK_TICK_MS = 1000;

let lastDashboardUpdate = null;
let lastLogAt = null;
let latestFrequency = null;
let dashboardRefreshInFlight = false;
let aiPanelRefreshInFlight = false;

function formatRelativeTime(date) {
    if (!date) return "--";

    const seconds = Math.max(
        0,
        Math.round((Date.now() - date.getTime()) / 1000)
    );

    if (seconds < 5) return "just now";
    if (seconds < 60) return `${seconds}s ago`;

    const minutes = Math.floor(seconds / 60);

    if (minutes < 60) {
        return `${minutes} min ago`;
    }

    const hours = Math.floor(minutes / 60);

    if (hours < 24) {
        return `${hours} hr ago`;
    }

    const days = Math.floor(hours / 24);

    return `${days} day${days === 1 ? "" : "s"} ago`;
}

function formatHourRange(hour) {
    if (hour === null || hour === undefined) {
        return "--";
    }

    const pad = value => String(value).padStart(2, "0");

    return `${pad(hour)}:00–${pad((hour + 1) % 24)}:00`;
}

function markDashboardUpdated() {
    lastDashboardUpdate = new Date();
    renderLiveStatus();
}

function renderLiveStatus() {
    const updatedElement = document.getElementById("lastUpdated");

    if (updatedElement && lastDashboardUpdate) {
        updatedElement.textContent =
            `🟢 Live · Last updated: ${lastDashboardUpdate.toLocaleTimeString()} ` +
            `(${formatRelativeTime(lastDashboardUpdate)})`;
    }

    const bannerElement = document.getElementById("logFrequencyBanner");

    if (bannerElement && latestFrequency) {
        const formatPeak = (hour, count) =>
            hour === null || hour === undefined
                ? "--"
                : `${formatHourRange(hour)} (${count} logs)`;

        bannerElement.textContent =
            `📊 Today: ${latestFrequency.today_logs ?? 0} logs` +
            ` | Last Hour: ${latestFrequency.last_hour_logs ?? 0}` +
            ` | Peak Hour Today: ${formatPeak(latestFrequency.peak_hour, latestFrequency.peak_count)}` +
            ` | All-Time Peak: ${formatPeak(latestFrequency.all_time_peak_hour, latestFrequency.all_time_peak_count)}` +
            ` | Latest Log: ${formatRelativeTime(lastLogAt)}`;
    }
}

async function loadLogFrequencyBanner() {
    try {
        const offset = new Date().getTimezoneOffset();

        const analytics = await fetchAPI(
            `/analytics/log-frequency?tz_offset_minutes=${offset}`
        );

        latestFrequency = analytics;

        lastLogAt = analytics.last_log_at
            ? new Date(analytics.last_log_at)
            : null;

        markDashboardUpdated();

    } catch (error) {
        console.error(
            "Log frequency banner error:",
            error
        );

        const updatedElement = document.getElementById("lastUpdated");

        if (updatedElement) {
            updatedElement.textContent =
                "🔴 Connection lost · retrying" +
                (lastDashboardUpdate
                    ? ` · last data ${formatRelativeTime(lastDashboardUpdate)}`
                    : "");
        }
    }
}

async function pollDashboard() {
    if (document.hidden || dashboardRefreshInFlight) {
        return;
    }

    dashboardRefreshInFlight = true;

    try {
        await refreshDashboard();

    } finally {
        dashboardRefreshInFlight = false;
    }
}

async function pollAIPanel() {
    if (document.hidden || aiPanelRefreshInFlight) {
        return;
    }

    aiPanelRefreshInFlight = true;

    try {
        await loadAIIncidentIntelligence();

    } finally {
        aiPanelRefreshInFlight = false;
    }
}

// --------------------------------------------------
// DASHBOARD INITIALIZATION
// --------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
    const isDashboardPage = Boolean(
        getElement("totalLogs") ||
        getElement("logTrendChart") ||
        getElement("serviceChart") ||
        getElement("recentLogsBody") ||
        getElement("refreshDashboard") ||
        getElement("incidentIdList")
    );

    if (!isDashboardPage) {
        return;
    }

    getElement("refreshDashboard")
        ?.addEventListener("click", pollDashboard);

    getElement("incidentPickerOpenOnly")
        ?.addEventListener("change", () => renderIncidentPicker(true));

    pollDashboard();
    pollAIPanel();

    setInterval(pollDashboard, DASHBOARD_REFRESH_MS);
    setInterval(pollAIPanel, AI_PANEL_REFRESH_MS);
    setInterval(renderLiveStatus, CLOCK_TICK_MS);

    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) {
            pollDashboard();
            pollAIPanel();
        }
    });
});