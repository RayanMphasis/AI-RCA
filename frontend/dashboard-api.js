/*
 * AI-RCA Dashboard API Integration
 *
 * Backend:
 * http://127.0.0.1:8000
 */

// --------------------------------------------------
// API CONFIGURATION
// --------------------------------------------------

window.API_URL = window.API_URL || "http://127.0.0.1:8000";
window.RCA_API_URL = window.RCA_API_URL || window.API_URL;


// --------------------------------------------------
// LOAD DASHBOARD SUMMARY
// --------------------------------------------------

async function loadDashboardSummary() {
    try {
        const response = await fetch(
            `${window.API_URL}/dashboard`,
            {
                method: "GET",
                headers: {
                    Accept: "application/json"
                }
            }
        );

        if (!response.ok) {
            throw new Error(
                `Dashboard request failed with HTTP ${response.status}`
            );
        }

        const payload = await response.json();
        const data = payload?.data || payload || {};
        const summary = data.summary || {};

        console.log("Dashboard summary loaded:", summary);

        const summaryElements = {
            totalIncidents: summary.total_incidents,
            totalLogs: summary.total_logs,
            totalReports: summary.total_reports,
            totalRecommendations: summary.total_recommendations
        };

        Object.entries(summaryElements).forEach(([id, value]) => {
            const element = document.getElementById(id);

            if (element && value !== undefined && value !== null) {
                element.textContent = value;
            }
        });

        return summary;

    } catch (error) {
        console.error(
            "Dashboard summary loading failed:",
            error
        );

        return null;
    }
}


// --------------------------------------------------
// LOAD ALERTS
// --------------------------------------------------

async function loadAlerts() {
    const container = document.querySelector(".alert-list");

    if (!container) {
        return;
    }

    container.innerHTML = `
        <p class="loading-message">
            Loading alerts...
        </p>
    `;

    try {
        const response = await fetch(
            `${window.RCA_API_URL}/alerts`,
            {
                method: "GET",
                headers: {
                    Accept: "application/json"
                }
            }
        );

        if (!response.ok) {
            throw new Error(
                `Alerts request failed with HTTP ${response.status}`
            );
        }

        const result = await response.json();
        const alerts = normalizeAlertsResponse(result);

        renderAlerts(container, alerts);

    } catch (error) {
        console.error(
            "Alerts loading failed:",
            error
        );

        renderAlertsError(
            container,
            error.message
        );
    }
}


// --------------------------------------------------
// NORMALIZE ALERT API RESPONSE
// --------------------------------------------------

function normalizeAlertsResponse(result) {

    if (Array.isArray(result)) {
        return result;
    }

    if (
        result &&
        Array.isArray(result.data)
    ) {
        return result.data;
    }

    if (
        result &&
        result.data &&
        Array.isArray(result.data.alerts)
    ) {
        return result.data.alerts;
    }

    if (
        result &&
        Array.isArray(result.alerts)
    ) {
        return result.alerts;
    }

    if (
        result &&
        result.data &&
        typeof result.data === "object"
    ) {
        return [result.data];
    }

    return [];
}


// --------------------------------------------------
// RENDER ALERTS
// --------------------------------------------------

function renderAlerts(container, alerts) {

    container.innerHTML = "";

    if (!alerts.length) {
        const emptyItem = document.createElement("div");

        emptyItem.className = "alert-item alert-empty";

        const title = document.createElement("strong");
        title.textContent = "No active alerts";

        const message = document.createElement("p");

        message.textContent =
            "The monitoring system has not returned any alerts.";

        emptyItem.appendChild(title);
        emptyItem.appendChild(message);

        container.appendChild(emptyItem);

        return;
    }

    alerts.forEach(alert => {
        const alertElement = createAlertElement(alert);
        container.appendChild(alertElement);
    });
}


// --------------------------------------------------
// CREATE ALERT ELEMENT
// --------------------------------------------------

function createAlertElement(alert) {

    const alertElement = document.createElement("div");

    alertElement.className = "alert-item";

    const indicator = document.createElement("span");

    indicator.className =
        `alert-indicator ${getAlertColourClass(alert)}`;

    const content = document.createElement("div");

    const titleElement = document.createElement("strong");
    titleElement.textContent = getAlertTitle(alert);

    const messageElement = document.createElement("p");
    messageElement.textContent = getAlertMessage(alert);

    content.appendChild(titleElement);
    content.appendChild(messageElement);

    alertElement.appendChild(indicator);
    alertElement.appendChild(content);

    return alertElement;
}


// --------------------------------------------------
// GET ALERT TITLE
// --------------------------------------------------

function getAlertTitle(alert) {

    return (
        alert.title ||
        alert.alert ||
        alert.name ||
        alert.severity ||
        "System Alert"
    );
}


// --------------------------------------------------
// GET ALERT MESSAGE
// --------------------------------------------------

function getAlertMessage(alert) {

    return (
        alert.message ||
        alert.description ||
        alert.root_cause ||
        alert.recommendation ||
        "An alert was detected by the monitoring system."
    );
}


// --------------------------------------------------
// GET ALERT COLOUR
// --------------------------------------------------

function getAlertColourClass(alert) {

    const severity = String(
        alert.severity ||
        alert.level ||
        ""
    ).toUpperCase();

    if (
        severity === "CRITICAL" ||
        severity === "HIGH" ||
        severity === "ERROR"
    ) {
        return "alert-red";
    }

    if (
        severity === "MEDIUM" ||
        severity === "WARNING" ||
        severity === "WARN"
    ) {
        return "alert-orange";
    }

    return "alert-green";
}


// --------------------------------------------------
// ALERT ERROR DISPLAY
// --------------------------------------------------

function renderAlertsError(container, errorMessage) {

    container.innerHTML = "";

    const errorItem = document.createElement("div");

    errorItem.className = "alert-item alert-error";

    const title = document.createElement("strong");
    title.textContent = "Unable to load alerts";

    const message = document.createElement("p");

    message.textContent =
        errorMessage ||
        "The backend could not be reached.";

    errorItem.appendChild(title);
    errorItem.appendChild(message);

    container.appendChild(errorItem);
}


// --------------------------------------------------
// LOAD RCA PANEL
// --------------------------------------------------

async function loadRCAPanel() {

    try {
        const response = await fetch(
            `${window.API_URL}/dashboard`
        );

        if (!response.ok) {
            throw new Error(
                `Dashboard request failed: ${response.status}`
            );
        }

        const payload = await response.json();
        const data = payload?.data || payload || {};

        const reports = Array.isArray(data.reports)
            ? data.reports
            : [];

        const recommendations = Array.isArray(data.recommendations)
            ? data.recommendations
            : [];

        const latest = reports.length
            ? reports[reports.length - 1]
            : null;

        const rootCauseEl =
            document.getElementById("dashboardRootCause");

        const confidenceEl =
            document.getElementById("dashboardConfidence");

        const fillEl =
            document.getElementById("dashboardConfidenceFill");

        const modelEl =
            document.getElementById("dashboardModelName");

        const recEl =
            document.getElementById("dashboardRecommendation");


        // A manually selected incident takes priority
        // over the latest report returned by the dashboard API.
        if (window.dashboardSelectedIncidentId != null) {
            return;
        }


        if (latest) {

            if (rootCauseEl) {
                rootCauseEl.textContent =
                    latest.root_cause ||
                    latest.rootCause ||
                    "No RCA report loaded.";
            }

            const confidence =
                latest.confidence_score != null
                    ? Number(latest.confidence_score) * 100
                    : 0;

            if (confidenceEl) {
                confidenceEl.textContent =
                    `${confidence.toFixed(0)}%`;
            }

            if (fillEl) {
                fillEl.style.width =
                    `${Math.max(0, Math.min(100, confidence))}%`;
            }

            if (modelEl) {
                modelEl.textContent =
                    latest.model_name ||
                    latest.model ||
                    "Model not recorded";
            }
        }

        if (recommendations.length && recEl) {

            const lastRecommendation =
                recommendations[recommendations.length - 1];

            const recommendationText =
                lastRecommendation.recommendation ||
                lastRecommendation.message;

            if (
                recommendationText &&
                typeof window.renderRecommendation === "function"
            ) {
                window.renderRecommendation(
                    recEl,
                    recommendationText
                );
            } else if (recommendationText) {
                recEl.textContent = recommendationText;
            }
        }

    } catch (error) {
        console.error(
            "RCA panel load failed:",
            error
        );
    }
}


// --------------------------------------------------
// LOAD INCIDENT SELECTOR
// --------------------------------------------------

async function loadIncidentSelector() {

    const selector =
        document.getElementById("incidentSelector");

    if (!selector) {
        return;
    }

    try {
        const response = await fetch(
            `${window.API_URL}/incidents`
        );

        if (!response.ok) {
            throw new Error(
                `Incidents request failed: ${response.status}`
            );
        }

        const payload = await response.json();
        const data = payload?.data || payload || {};

        const incidents = Array.isArray(data.incidents)
            ? data.incidents
            : Array.isArray(data)
                ? data
                : [];

        selector.innerHTML = `
            <option value="">Select an incident</option>
        `;

        if (!incidents.length) {

            const defaultServices = [
                "Payment Service",
                "User Service",
                "Order Service",
                "Notification Service",
                "Inventory Service",
                "API Gateway"
            ];

            defaultServices.forEach((name, index) => {

                const option = document.createElement("option");

                option.value = index + 1;
                option.textContent = name;

                selector.appendChild(option);
            });

            return;
        }

        incidents.forEach(incident => {

            const option = document.createElement("option");

            option.value =
                incident.id ??
                incident.incident_id ??
                "";

            option.textContent =
                incident.title ||
                incident.name ||
                `Incident ${incident.id ?? incident.incident_id ?? ""}`;

            selector.appendChild(option);
        });

    } catch (error) {
        console.error(
            "Incident selector load failed:",
            error
        );
    }
}


// --------------------------------------------------
// INITIALIZE DASHBOARD
// --------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {

    console.log("AI-RCA Dashboard API initialized.");

    loadDashboardSummary();

    loadAlerts();

    loadRCAPanel();

    loadIncidentSelector();

});