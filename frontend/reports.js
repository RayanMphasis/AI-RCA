
window.API_URL = window.API_URL || "http://127.0.0.1:8000";

let allReports = [];
let reportConfidenceChart = null;

// Escape values before inserting them into HTML.
function escapeHtml(value) {
    return String(value ?? "-").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}

// Format date and time as plain text, e.g. "07 Dec 2026, 05:27:11 AM".
function formatDateText(value) {
    if (!value) return "-";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return String(value);

    return date.toLocaleString("en-GB", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: true
    });
}

// Format date and time (HTML-escaped).
function formatDate(value) {
    return escapeHtml(formatDateText(value));
}

// Severity badge.
function getSeverityClass(severity) {
    const level = String(severity || "INFO").toUpperCase();

    if (level === "CRITICAL") return "critical";
    if (level === "ERROR") return "error";
    if (level === "WARNING") return "warning";

    return "info";
}

// Convert confidence to a safe percentage.
function getConfidence(report) {
    if (report.confidence_score == null) return null;

    const value = Number(report.confidence_score);

    if (!Number.isFinite(value)) return null;

    return Math.min(100, Math.max(0, value * 100));
}

// Create report history filters without changing reports.html.
function createReportFilters() {
    const container = document.getElementById("reportContainer");

    if (!container || document.getElementById("reportFilters")) return;

    const filters = document.createElement("section");
    filters.id = "reportFilters";
    filters.className = "report-filters";

    filters.innerHTML = `
        <div class="report-filter-heading">
            <div>
                <h3>Report History</h3>
                <p>Search and filter your RCA reports</p>
            </div>
            <span id="reportCount" class="report-count">0 reports</span>
        </div>

        <div class="report-filter-controls">
            <input
                type="search"
                id="reportSearch"
                placeholder="Search by Log ID, Report ID or service..."
                aria-label="Search reports"
            >

            <select id="severityFilter" aria-label="Filter by severity">
                <option value="ALL">All Severities</option>
                <option value="CRITICAL">Critical</option>
                <option value="ERROR">Error</option>
                <option value="WARNING">Warning</option>
                <option value="INFO">Info</option>
            </select>

            <input
                type="date"
                id="reportDateFilter"
                aria-label="Filter reports by date"
            >

            <button type="button" id="clearReportFilters">
                Clear Filters
            </button>
        </div>
    `;

    container.parentNode.insertBefore(filters, container);

    document.getElementById("reportSearch")
        .addEventListener("input", applyReportFilters);

    document.getElementById("severityFilter")
        .addEventListener("change", applyReportFilters);

    document.getElementById("reportDateFilter")
        .addEventListener("change", applyReportFilters);

    document.getElementById("clearReportFilters")
        .addEventListener("click", () => {
            document.getElementById("reportSearch").value = "";
            document.getElementById("severityFilter").value = "ALL";
            document.getElementById("reportDateFilter").value = "";

            applyReportFilters();
        });
}

// Load report history from backend.
async function loadReports() {
    const container = document.getElementById("reportContainer");

    if (!container) return;

    createReportFilters();

    container.innerHTML = "<p>Loading reports...</p>";

    try {
        const response = await fetch(`${window.API_URL}/reports`);

        if (!response.ok) {
            throw new Error(`Reports request failed: ${response.status}`);
        }

        const payload = await response.json();

        allReports =
            payload?.data?.reports ??
            payload?.reports ??
            (Array.isArray(payload?.data) ? payload.data : []);

        if (!Array.isArray(allReports)) {
            allReports = [];
        }

        applyReportFilters();

    } catch (error) {
        console.error("Reports failed to load:", error);
        container.innerHTML =
            "<p>Unable to load reports. Please try again.</p>";
    }
}

// Apply search, severity and date filters.
function applyReportFilters() {
    const searchValue =
        document.getElementById("reportSearch")?.value
            .trim()
            .toLowerCase() || "";

    const severityValue =
        document.getElementById("severityFilter")?.value || "ALL";

    const dateValue =
        document.getElementById("reportDateFilter")?.value || "";

    const filteredReports = allReports.filter(report => {
        const searchableText = [
            report.id,
            report.log_id,
            report.incident_id,
            report.severity,
            report.alert,
            report.root_cause,
            report.recommendation,
            report.model_name
        ].join(" ").toLowerCase();

        const matchesSearch =
            !searchValue || searchableText.includes(searchValue);

        const matchesSeverity =
            severityValue === "ALL" ||
            String(report.severity || "").toUpperCase() === severityValue;

        const reportDate = report.generated_at
            ? new Date(report.generated_at)
            : null;

        const matchesDate =
            !dateValue ||
            (
                reportDate &&
                !Number.isNaN(reportDate.getTime()) &&
                reportDate.toISOString().slice(0, 10) === dateValue
            );

        return matchesSearch && matchesSeverity && matchesDate;
    });

    const countElement = document.getElementById("reportCount");

    if (countElement) {
        countElement.textContent =
            `${filteredReports.length} of ${allReports.length} reports`;
    }

    renderReportHistory(filteredReports);
}

// Display report history.
function renderReportHistory(reports) {
    const container = document.getElementById("reportContainer");

    if (!container) return;

    container.innerHTML = "";

    if (!reports.length) {
        container.innerHTML = `
            <div class="report-empty-state">
                <i class="fa-regular fa-folder-open"></i>
                <h3>No matching reports</h3>
                <p>Try changing your search or filter settings.</p>
            </div>
        `;
        return;
    }

    reports.forEach(report => {
        const severityClass = getSeverityClass(report.severity);
        const confidence = getConfidence(report);

        const card = document.createElement("article");
        card.className = "report-card enhanced-report-card";

        card.innerHTML = `
            <div class="report-card-header">
                <div>
                    <h3>RCA Report #${escapeHtml(report.id)}</h3>
                    <p>
                        Log ID: ${escapeHtml(report.log_id)}
                        &nbsp; · &nbsp;
                        Incident ID: ${escapeHtml(report.incident_id)}
                    </p>
                </div>

                <span class="severity-badge ${severityClass}">
                    ${escapeHtml(report.severity || "INFO")}
                </span>
            </div>

            <div class="report-summary-grid">
                <div class="report-summary-item">
                    <span>Root Cause</span>
                    <strong>${escapeHtml(report.root_cause)}</strong>
                </div>

                <div class="report-summary-item">
                    <span>Recommendation</span>
                    ${window.recommendationHtml ? window.recommendationHtml(report.recommendation) : `<p>${escapeHtml(report.recommendation)}</p>`}
                </div>
            </div>

            <div class="report-confidence">
                <div class="report-confidence-heading">
                    <span>Analysis Confidence</span>
                    <strong>
                        ${confidence !== null
                            ? `${confidence.toFixed(0)}%`
                            : "Not available"}
                    </strong>
                </div>

                <div
                    class="report-confidence-track"
                    role="progressbar"
                    aria-label="RCA confidence"
                    aria-valuemin="0"
                    aria-valuemax="100"
                    aria-valuenow="${confidence ?? 0}"
                >
                    <div
                        class="report-confidence-fill"
                        style="width: ${confidence ?? 0}%"
                    ></div>
                </div>
            </div>

            <div class="report-metadata">
                <span>
                    <strong>Model:</strong>
                    ${escapeHtml(report.model_name)}
                </span>

                <span>
                    <strong>Generated:</strong>
                    ${formatDate(report.generated_at)}
                </span>
            </div>

            <div class="report-card-actions">
                <button type="button" class="download-btn">
                    <i class="fa-solid fa-file-pdf"></i>
                    Download Report
                </button>
            </div>
        `;

        card.querySelector(".download-btn").addEventListener("click", () => {
            printReport(report);
        });

        container.appendChild(card);
    });
}

// Generate RCA report for a specific Log ID.
async function generateReport() {
    const input = document.getElementById("message");
    const button = document.getElementById("generateReportBtn");

    if (!input || !button) return;

    const logId = input.value.trim();

    if (!/^\d+$/.test(logId) || Number(logId) <= 0) {
        alert("Please enter a valid Log ID.");
        return;
    }

    const originalText = button.innerHTML;

    button.disabled = true;
    button.textContent = "Generating Report...";

    try {
        const response = await fetch(
            `${window.API_URL}/reports/generate/${encodeURIComponent(logId)}`,
            {
                method: "POST",
                headers: {
                    "Accept": "application/json"
                }
            }
        );

        const payload = await response.json();

        if (!response.ok || payload.success === false) {
            throw new Error(
                payload.detail ||
                payload.message ||
                "Unable to generate RCA report."
            );
        }

        const result = payload?.data ?? payload;
        const report = result?.report;

        if (!report) {
            throw new Error("No report details were returned.");
        }

        renderGeneratedReport(report, result);

        await loadReports();

    } catch (error) {
        console.error("Report generation failed:", error);
        alert(error.message || "Unable to generate report.");

    } finally {
        button.disabled = false;
        button.innerHTML = originalText;
    }
}

// Display newly generated report.
function renderGeneratedReport(report, result = {}) {
    const container = document.getElementById("generatedReportContainer");

    if (!container) return;

    const confidence = getConfidence(report);
    const severityClass = getSeverityClass(report.severity);

    const fields = [
        ["Report ID", report.id],
        ["Log ID", report.log_id],
        ["Incident ID", report.incident_id],
        ["Analysis Source", result.analysis_source],
        ["Model", report.model_name],
        ["Logs Analyzed", result.logs_analyzed],
        ["Generated At", formatDate(report.generated_at)]
    ];

    const rows = fields.map(([label, value]) => `
        <div class="report-field">
            <strong>${escapeHtml(label)}:</strong>
            <span>${escapeHtml(value)}</span>
        </div>
    `).join("");

    container.innerHTML = `
        <article class="report-card generated enhanced-generated-report">

            <div class="report-card-header">
                <div>
                    <h3>Generated RCA Report #${escapeHtml(report.id)}</h3>
                    <p>Log ID: ${escapeHtml(report.log_id)}</p>
                </div>

                <span class="severity-badge ${severityClass}">
                    ${escapeHtml(report.severity)}
                </span>
            </div>

            <div class="report-highlight-section">
                <span>Root Cause Analysis</span>
                <p>${escapeHtml(report.root_cause)}</p>
            </div>

            <div class="report-highlight-section recommendation-highlight">
                <span>Recommended Resolution</span>
                ${window.recommendationHtml ? window.recommendationHtml(report.recommendation) : `<p>${escapeHtml(report.recommendation)}</p>`}
            </div>

            <div class="report-confidence">
                <div class="report-confidence-heading">
                    <span>Analysis Confidence</span>
                    <strong>
                        ${confidence !== null
                            ? `${confidence.toFixed(0)}%`
                            : "Not available"}
                    </strong>
                </div>

                <div class="report-confidence-track">
                    <div
                        class="report-confidence-fill"
                        style="width: ${confidence ?? 0}%"
                    ></div>
                </div>
            </div>

            <div class="report-fields">
                ${rows}
            </div>

            <div class="report-chart">
                <canvas id="reportConfidenceChart" height="100"></canvas>
            </div>

            <button
                type="button"
                class="download-btn"
                id="downloadGeneratedReport"
            >
                <i class="fa-solid fa-file-pdf"></i>
                Download Report
            </button>

        </article>
    `;

    document.getElementById("downloadGeneratedReport")
        .addEventListener("click", () => {
            printReport({
                ...report,
                analysis_source: result.analysis_source,
                logs_analyzed: result.logs_analyzed
            });
        });

    container.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });

    const canvas = document.getElementById("reportConfidenceChart");

    if (canvas && typeof Chart !== "undefined" && confidence !== null) {
        if (reportConfidenceChart) {
            reportConfidenceChart.destroy();
        }

        reportConfidenceChart = new Chart(canvas, {
            type: "doughnut",

            data: {
                labels: ["Confidence", "Remaining"],

                datasets: [{
                    data: [confidence, 100 - confidence],
                    backgroundColor: ["#4f46e5", "#e5eaf2"],
                    borderWidth: 0
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: {
                        position: "bottom"
                    }
                }
            }
        });
    }
}

// Printable PDF report.
function printReport(report) {
    const printWindow = window.open("", "_blank");

    if (!printWindow) {
        alert("Please allow pop-ups to download the report.");
        return;
    }

    const confidence = getConfidence(report);

    const fields = [
        ["Report ID", report.id],
        ["Log ID", report.log_id],
        ["Incident ID", report.incident_id],
        ["Severity", report.severity],
        ["Analysis Source", report.analysis_source],
        ["Alert", report.alert],
        ["Root Cause", report.root_cause],
        ["Recommendation", report.recommendation],
        ["Confidence", confidence !== null ? `${confidence.toFixed(0)}%` : "-"],
        ["Model", report.model_name],
        ["Logs Analyzed", report.logs_analyzed],
        ["Generated At", formatDateText(report.generated_at)]
    ];

    const rows = fields.map(([label, value]) => `
        <section class="field">
            <strong>${escapeHtml(label)}</strong>
            <p>${escapeHtml(value)}</p>
        </section>
    `).join("");

    printWindow.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>AI-RCA Report #${escapeHtml(report.id)}</title>

            <style>
                body {
                    font-family: Arial, sans-serif;
                    color: #1e293b;
                    padding: 35px;
                    line-height: 1.6;
                }

                h1 {
                    color: #4338ca;
                    border-bottom: 3px solid #4f46e5;
                    padding-bottom: 14px;
                }

                .subtitle {
                    color: #64748b;
                    margin-bottom: 28px;
                }

                .field {
                    margin: 18px 0;
                    padding: 12px 0;
                    border-bottom: 1px solid #e2e8f0;
                }

                .field strong {
                    display: block;
                    color: #64748b;
                    font-size: 12px;
                    text-transform: uppercase;
                }

                .field p {
                    margin: 5px 0 0;
                    white-space: pre-wrap;
                }

                @media print {
                    body {
                        padding: 10px;
                    }
                }
            </style>
        </head>

        <body>
            <h1>AI-Powered Root Cause Analysis</h1>
            <p class="subtitle">AI-RCA · Technical Incident Report</p>

            ${rows}

            <script>
                window.onload = function() {
                    window.print();
                };
            <\/script>
        </body>
        </html>
    `);

    printWindow.document.close();
}

// Initialize Reports page.
document.addEventListener("DOMContentLoaded", () => {
    const generateButton = document.getElementById("generateReportBtn");

    if (generateButton) {
        generateButton.addEventListener("click", generateReport);
    }

    loadReports();
});
