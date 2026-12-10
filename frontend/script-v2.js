window.API_URL = window.API_URL || "http://127.0.0.1:8000";

let logTrendChart = null;
let serviceChart = null;
let errorMessagesChart = null;
let dashboardLogs = [];

async function fetchAPI(endpoint) {
    const response = await fetch(`${window.API_URL}${endpoint}`);

    if (!response.ok) {
        throw new Error(`${endpoint} failed: HTTP ${response.status}`);
    }

    return await response.json();
}

function severityBucket(sev) {
    const s = String(sev || "").toUpperCase();
    if (s === "ERROR" || s === "CRITICAL" || s === "HIGH") return "error";
    if (s === "WARNING" || s === "MEDIUM" || s === "LOW") return "warning";
    if (s === "INFO") return "info";
    return null;
}

function countBySeverity(logs, bucket) {
    return logs.filter(l => severityBucket(l.severity) === bucket).length;
}

function getLogs(payload) {
    return payload?.data?.logs || [];
}

// 1. Dashboard KPI cards
async function loadDashboardSummary() {

 try {

  const payload = await fetchAPI("/dashboard");

  const data = payload.data || {};

  const summary = data.summary || {};

  const logSeverity = data.log_severity || {};

  document.getElementById("totalLogs").textContent =
   summary.total_logs ?? 0;

  document.getElementById("totalErrors").textContent =
   (logSeverity.error || 0) +
   (logSeverity.critical || 0);

  document.getElementById("totalWarnings").textContent =
   logSeverity.warning || 0;

  document.getElementById("totalFindings").textContent =
   summary.total_reports ?? 0;

  dashboardLogs = data.logs || [];

  markDashboardUpdated();

  renderRCA(data.reports || []);

 } catch (error) {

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

        let values = [
            data.error_count || 0,
            data.warning_count || 0,
            data.info_count || 0
        ];

        if (values.every(v => v === 0)) {
            try {
                const logsPayload = await fetchAPI("/logs");
                const logs = getLogs(logsPayload);
                if (logs.length > 0) {
                    values = [
                        countBySeverity(logs, "error"),
                        countBySeverity(logs, "warning"),
                        countBySeverity(logs, "info")
                    ];
                } else if (dashboardLogs.length > 0) {
                    values = [
                        countBySeverity(dashboardLogs, "error"),
                        countBySeverity(dashboardLogs, "warning"),
                        countBySeverity(dashboardLogs, "info")
                    ];
                }
            } catch (fetchError) {
                if (dashboardLogs.length > 0) {
                    values = [
                        countBySeverity(dashboardLogs, "error"),
                        countBySeverity(dashboardLogs, "warning"),
                        countBySeverity(dashboardLogs, "info")
                    ];
                }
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

        try {
            const logsPayload = await fetchAPI("/logs");
            const logs = getLogs(logsPayload);
            const values = [
                countBySeverity(logs, "error"),
                countBySeverity(logs, "warning"),
                countBySeverity(logs, "info")
            ];

            const canvas = document.getElementById("logTrendChart");
            if (canvas && logTrendChart) {
                logTrendChart.destroy();
            }
            if (canvas) {
                logTrendChart = new Chart(canvas, {
                    type: "bar",
                    data: {
                        labels: ["Error", "Warning", "Info"],
                        datasets: [{
                            label: "Number of Logs",
                            data: values,
                            backgroundColor: ["#ef4444", "#f59e0b", "#3b82f6"],
                            borderRadius: 7
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { display: false } },
                        scales: { y: { beginAtZero: true } }
                    }
                });
            }
        } catch (fetchError) {
            console.error("Log trend fallback error:", fetchError);
        }
    }
}

// 3. Logs by Service
async function loadServiceDistribution() {
    try {
        const payload = await fetchAPI("/logs");
        let logs = getLogs(payload);

        if (!logs.length && dashboardLogs.length > 0) {
            logs = dashboardLogs;
        }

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
        const status = await fetchAPI("/system/status");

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

        if (!container) return;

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

        const statusList =
            document.getElementById("serviceStatusList");

        if (statusList) {
            statusList.textContent =
                "Unable to retrieve service health.";
        }
    }
}

// 5. Top Error Messages
async function loadErrorMessages() {
    try {
        const payload = await fetchAPI("/logs");
        let logs = getLogs(payload);

        if (!logs.length && dashboardLogs.length > 0) {
            logs = dashboardLogs;
        }

        const counts = {};
        logs.forEach(log => {
            if (severityBucket(log.severity) === "error") {
                const msg = log.message || "Unknown error";
                counts[msg] = (counts[msg] || 0) + 1;
            }
        });

        const sorted = Object.entries(counts)
            .sort((a, b) => b[1] - a[1])
            .slice(0, 6);

        const labels = sorted.map(e => e[0]);
        const values = sorted.map(e => e[1]);

        const canvas = document.getElementById("errorMessagesChart");
        if (!canvas) throw new Error("errorMessagesChart canvas not found");

        if (errorMessagesChart) errorMessagesChart.destroy();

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
                plugins: { legend: { display: false } },
                scales: { x: { beginAtZero: true } }
            }
        });

        if (!labels.length) {
            canvas.parentElement.innerHTML = "<p style='color:var(--muted);padding:20px;'>No error messages found.</p>";
        }
    } catch (error) {
        console.error("Error messages chart error:", error);
    }
}

// 6. Recent Logs
async function loadRecentLogs() {
    try {
        const payload = await fetchAPI("/logs");
        let logs = getLogs(payload);

        if (!logs.length && dashboardLogs.length > 0) {
            logs = dashboardLogs;
        }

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

// 7. RCA Findings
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

    // Once the user has picked an incident, its RCA stays on screen; background
    // refreshes must not replace it with the latest report.
    if (window.dashboardSelectedIncidentId != null) return;

    const latest = reports[0];

    if (latest) {
        renderRCAReport(latest);
    }
}

function renderRCAReport(report) {
    document.getElementById("dashboardRootCause").textContent =
        report.root_cause || "Not available";

    const recEl = document.getElementById("dashboardRecommendation");
    if (report.recommendation && typeof window.renderRecommendation === "function") {
        window.renderRecommendation(recEl, report.recommendation);
    } else {
        recEl.textContent = report.recommendation || "No recommendation available";
    }

    const confidence =
        Number(report.confidence_score || 0) * 100;

    document.getElementById("dashboardConfidence").textContent =
        `${confidence.toFixed(0)}%`;

    document.getElementById("dashboardConfidenceFill").style.width =
        `${Math.min(100, Math.max(0, confidence))}%`;

    document.getElementById("dashboardModelName").textContent =
        report.model_name || "Model not recorded";
}

// ---------------------------------------------------------------------------
// Incident-ID picker: click an incident to generate its RCA in the panel.
// ---------------------------------------------------------------------------

window.dashboardSelectedIncidentId = null;
let pickerIncidents = [];
let pickerRenderKey = "";
let pickerLoadingIncidentId = null;
// Incremented per click so a slow response for an earlier click can't
// overwrite the RCA of the incident the user picked afterwards.
let rcaRequestToken = 0;

// Incident severities are Critical / High / Medium / Low.
function incidentSeverityBucket(severity) {
    const s = String(severity || "").toUpperCase();
    if (s === "CRITICAL" || s === "HIGH" || s === "ERROR") return "error";
    if (s === "MEDIUM" || s === "WARNING") return "warning";
    return "info";
}

function isIncidentOpen(incident) {
    return String(incident.status || "").toUpperCase() !== "RESOLVED";
}

async function loadIncidentPicker() {
    try {
        const payload = await fetchAPI("/incidents");
        const incidents = payload?.data?.incidents || [];

        pickerIncidents = incidents
            .filter(incident => incident.id != null)
            .sort((a, b) => b.id - a.id);

        renderIncidentPicker();
    } catch (error) {
        console.error("Incident picker error:", error);

        const list = document.getElementById("incidentIdList");
        if (list && !pickerIncidents.length) {
            list.innerHTML =
                '<span class="log-id-empty">Unable to load incidents.</span>';
        }
    }
}

function renderIncidentPicker(force = false) {
    const list = document.getElementById("incidentIdList");
    if (!list) return;

    const openOnly =
        document.getElementById("incidentPickerOpenOnly")?.checked || false;

    const incidents = openOnly
        ? pickerIncidents.filter(isIncidentOpen)
        : pickerIncidents;

    // Skip re-rendering when nothing changed, so polling doesn't reset the
    // list's scroll position under the user.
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

        const selected = incident.id === window.dashboardSelectedIncidentId;
        chip.setAttribute("aria-selected", String(selected));
        if (selected) chip.classList.add("selected");
        if (incident.id === pickerLoadingIncidentId) chip.classList.add("loading");

        chip.title =
            `${incident.severity || "Unknown"} · ${incident.status || "UNKNOWN"} · ` +
            `${incident.service || "Unknown service"}\n` +
            `${incident.root_cause || ""}`;

        const dot = document.createElement("span");
        dot.className = "log-id-dot";

        const label = document.createElement("span");
        label.textContent = `#${incident.id}`;

        chip.append(dot, label);
        chip.addEventListener("click", () => analyzeIncidentFromPicker(incident));

        list.appendChild(chip);
    });
}

function showSelectedIncidentHeader(incident) {
    const severityEl = document.getElementById("incidentSeverity");
    if (severityEl) {
        severityEl.className =
            `severity ${incidentSeverityBucket(incident.severity)}`;
        severityEl.textContent =
            `${String(incident.severity || "INCIDENT").toUpperCase()} · ` +
            `${String(incident.status || "").toUpperCase()}`;
    }

    document.getElementById("incidentTitle").textContent =
        `Incident #${incident.id} · ${incident.service || "Unknown service"}`;

    // Timestamps are UTC; the API omits the zone suffix.
    const raw = String(incident.created_at || "");
    const when = raw
        ? new Date(/(Z|[+-]\d\d:\d\d)$/i.test(raw) ? raw : `${raw}Z`).toLocaleString()
        : "";

    document.getElementById("incidentDescription").textContent =
        `${incident.root_cause || "No description recorded."}` +
        `${when ? ` (opened ${when})` : ""}`;
}

function showRCAMessage(rootCauseText, recommendationText) {
    document.getElementById("dashboardRootCause").textContent = rootCauseText;
    document.getElementById("dashboardRecommendation").textContent = recommendationText;
    document.getElementById("dashboardConfidence").textContent = "--";
    document.getElementById("dashboardConfidenceFill").style.width = "0%";
    document.getElementById("dashboardModelName").textContent = "";
}

async function analyzeIncidentFromPicker(incident) {
    const token = ++rcaRequestToken;

    window.dashboardSelectedIncidentId = incident.id;
    pickerLoadingIncidentId = incident.id;
    renderIncidentPicker();

    showSelectedIncidentHeader(incident);
    showRCAMessage(
        `Generating root cause analysis for incident #${incident.id}...`,
        "Analyzing the incident and its linked logs. Reports that already " +
        "exist load instantly; new ones can take longer if the AI model is enabled."
    );

    try {
        const response = await fetch(
            `${window.API_URL}/incidents/${encodeURIComponent(incident.id)}/analyze`,
            { method: "POST", headers: { Accept: "application/json" } }
        );

        const payload = await response.json().catch(() => ({}));

        if (!response.ok) {
            throw new Error(payload.detail || `HTTP ${response.status}`);
        }

        if (token !== rcaRequestToken) return;

        const result = payload?.data || {};
        const report = result.report;
        if (!report) throw new Error("The server returned no report.");

        renderRCAReport(report);

        const details = [report.model_name || "Model not recorded"];
        if (result.analysis_source) details.push(result.analysis_source);
        if (result.logs_analyzed != null) {
            details.push(
                `${result.logs_analyzed} linked log${result.logs_analyzed === 1 ? "" : "s"}`
            );
        }
        document.getElementById("dashboardModelName").textContent =
            details.join(" · ");

    } catch (error) {
        if (token !== rcaRequestToken) return;

        console.error(`RCA generation failed for incident ${incident.id}:`, error);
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

// 7. Refresh everything
async function refreshDashboard() {
    const button = document.getElementById("refreshDashboard");

    if (button) button.disabled = true;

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
        if (button) button.disabled = false;
    }
}

async function loadAIIncidentIntelligence() {

    try {

        const data = await fetchAPI(
            "/logs/latest-error"
        );

        document.getElementById("aiSeverity").textContent =
            data.severity || "--";

        document.getElementById("aiService").textContent =
            data.service_name || "--";

        document.getElementById("aiIssue").textContent =
            data.message || "--";

        document.getElementById("aiSource").textContent =
    data.status_message
        ? "Existing RCA Found"
        : (data.source || "NEW");

        document.getElementById("aiSimilarity").textContent =
    data.similarity_score
        ? `${Math.round(data.similarity_score)}%`
        : "Direct Match";

        document.getElementById("aiRecommendation").textContent =
            data.recommendation || "--";

    } catch (error) {

        console.error(
            "AI Intelligence panel error:",
            error
        );

    }

}

// ---------------------------------------------------------------------------
// Real-time updates
// ---------------------------------------------------------------------------

// How often the dashboard data is re-fetched while the tab is visible.
const DASHBOARD_REFRESH_MS = 15000;
// The AI panel may trigger a fresh RCA for a new error, so it polls slower.
const AI_PANEL_REFRESH_MS = 60000;
// How often the relative "x seconds ago" labels are re-rendered.
const CLOCK_TICK_MS = 1000;

let lastDashboardUpdate = null;
let lastLogAt = null;
let latestFrequency = null;
let dashboardRefreshInFlight = false;
let aiPanelRefreshInFlight = false;

function formatRelativeTime(date) {
    if (!date) return "--";

    const seconds = Math.max(0, Math.round((Date.now() - date.getTime()) / 1000));

    if (seconds < 5) return "just now";
    if (seconds < 60) return `${seconds}s ago`;

    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes} min ago`;

    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours} hr ago`;

    const days = Math.floor(hours / 24);
    return `${days} day${days === 1 ? "" : "s"} ago`;
}

function formatHourRange(hour) {
    if (hour === null || hour === undefined) return "--";

    const pad = (value) => String(value).padStart(2, "0");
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
        lastLogAt = analytics.last_log_at ? new Date(analytics.last_log_at) : null;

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
    // Skip while hidden or while the previous refresh is still running,
    // so slow responses never pile up overlapping requests.
    if (document.hidden || dashboardRefreshInFlight) return;

    dashboardRefreshInFlight = true;
    try {
        await refreshDashboard();
    } finally {
        dashboardRefreshInFlight = false;
    }
}

async function pollAIPanel() {
    if (document.hidden || aiPanelRefreshInFlight) return;

    aiPanelRefreshInFlight = true;
    try {
        await loadAIIncidentIntelligence();
    } finally {
        aiPanelRefreshInFlight = false;
    }
}

document.addEventListener("DOMContentLoaded", () => {

    document.getElementById("refreshDashboard")
        ?.addEventListener("click", pollDashboard);

    document.getElementById("incidentPickerOpenOnly")
        ?.addEventListener("change", () => renderIncidentPicker(true));

    pollDashboard();
    pollAIPanel();

    setInterval(pollDashboard, DASHBOARD_REFRESH_MS);
    setInterval(pollAIPanel, AI_PANEL_REFRESH_MS);
    setInterval(renderLiveStatus, CLOCK_TICK_MS);

    // Catch up immediately when the user returns to the tab.
    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) {
            pollDashboard();
            pollAIPanel();
        }
    });

});