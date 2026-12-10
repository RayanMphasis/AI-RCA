window.API_URL = window.API_URL || "http://127.0.0.1:8000";

let currentAlerts = [];

// --------------------------------------------------
// Normalize API response
// --------------------------------------------------

function normalizeAlertsResponse(payload) {
    if (Array.isArray(payload)) return payload;
    if (payload && Array.isArray(payload.data)) return payload.data;

    if (payload && payload.data && Array.isArray(payload.data.alerts)) {
        return payload.data.alerts;
    }

    if (payload && Array.isArray(payload.alerts)) {
        return payload.alerts;
    }

    if (payload && payload.data && typeof payload.data === "object") {
        return [payload.data];
    }

    return [];
}

// --------------------------------------------------
// Notification badge
// --------------------------------------------------

function updateNotificationBadge(count) {
    const badge = document.getElementById("notificationCount");

    if (!badge) return;

    const previous = Number(
        badge.dataset.count || badge.textContent || 0
    );

    badge.textContent = String(count);
    badge.dataset.count = String(count);

    if (count > previous) {
        badge.classList.remove("pulse");
        void badge.offsetWidth;
        badge.classList.add("pulse");
    }

    // Hide badge when there are no NEW alerts
    badge.style.display = count > 0 ? "inline-flex" : "none";
}

// --------------------------------------------------
// Update summary cards
// --------------------------------------------------

function updateAlertOverview(alerts) {
    const total = alerts.length;

    const newCount = alerts.filter(
        alert => String(alert.status || "NEW").toUpperCase() === "NEW"
    ).length;

    const acknowledgedCount = alerts.filter(
        alert => String(alert.status || "").toUpperCase() === "ACKNOWLEDGED"
    ).length;

    const resolvedCount = alerts.filter(
        alert => String(alert.status || "").toUpperCase() === "RESOLVED"
    ).length;

    const totalElement = document.getElementById("totalAlertsCount");
    const newElement = document.getElementById("newAlertsCount");
    const acknowledgedElement = document.getElementById("acknowledgedAlertsCount");
    const resolvedElement = document.getElementById("resolvedAlertsCount");

    if (totalElement) totalElement.textContent = total;
    if (newElement) newElement.textContent = newCount;
    if (acknowledgedElement) acknowledgedElement.textContent = acknowledgedCount;
    if (resolvedElement) resolvedElement.textContent = resolvedCount;
}

// --------------------------------------------------
// Mobile notification status
// --------------------------------------------------

function createNotificationStatus(alert) {
    const status = document.createElement("p");

    status.className = "alert-notification-status";

    const ntfyStatus = String(
        alert.ntfy_status || "PENDING"
    ).toUpperCase();

    const attempts = Number(alert.ntfy_attempts || 0);

    status.textContent =
        `Mobile Notification: ${ntfyStatus} | Attempts: ${attempts}`;

    if (ntfyStatus === "SENT") {
        status.style.color = "green";
    } else if (ntfyStatus === "FAILED") {
        status.style.color = "red";
    } else {
        status.style.color = "orange";
    }

    if (alert.ntfy_error) {
        status.title = alert.ntfy_error;
    }

    return status;
}

// --------------------------------------------------
// Alert status display
// --------------------------------------------------

function createAlertStatus(alert) {
    const status = document.createElement("p");

    status.className = "alert-current-status";

    const currentStatus = String(
        alert.status || "NEW"
    ).toUpperCase();

    status.textContent = `Alert Status: ${currentStatus}`;

    status.style.fontWeight = "bold";

    if (currentStatus === "RESOLVED") {
        status.style.color = "green";
    } else if (currentStatus === "ACKNOWLEDGED") {
        status.style.color = "#1976d2";
    } else {
        status.style.color = "#d97706";
    }

    return status;
}

// --------------------------------------------------
// Alert metadata: ID, Log ID and timestamp
// --------------------------------------------------

function createAlertMetadata(alert) {
    const metadata = document.createElement("p");

    metadata.className = "alert-metadata";

    let createdAt = "Time unavailable";

    if (alert.created_at) {
        const date = new Date(alert.created_at);

        if (!Number.isNaN(date.getTime())) {
            createdAt = date.toLocaleString();
        }
    }

    metadata.textContent =
        `Alert ID: ${alert.id ?? "N/A"} | Log ID: ${alert.log_id ?? "N/A"} | Created: ${createdAt}`;

    return metadata;
}

// --------------------------------------------------
// Alert action buttons
// --------------------------------------------------

function createAlertActions(alert) {
    const actions = document.createElement("div");

    actions.className = "alert-actions";

    actions.style.display = "flex";
    actions.style.gap = "10px";
    actions.style.marginTop = "10px";
    actions.style.flexWrap = "wrap";

    const currentStatus = String(
        alert.status || "NEW"
    ).toUpperCase();

    if (currentStatus === "RESOLVED") {
        const resolvedText = document.createElement("span");

        resolvedText.textContent = "This alert has been resolved.";
        resolvedText.style.color = "green";

        actions.appendChild(resolvedText);

        return actions;
    }

    if (currentStatus === "NEW") {
        const acknowledgeButton = document.createElement("button");

        acknowledgeButton.textContent = "Acknowledge";
        acknowledgeButton.className = "acknowledge-alert-btn";

        acknowledgeButton.style.padding = "7px 14px";
        acknowledgeButton.style.border = "none";
        acknowledgeButton.style.borderRadius = "5px";
        acknowledgeButton.style.backgroundColor = "#1976d2";
        acknowledgeButton.style.color = "white";
        acknowledgeButton.style.cursor = "pointer";

        acknowledgeButton.addEventListener("click", async () => {
            await updateAlertStatus(
                alert.id,
                "acknowledge",
                acknowledgeButton
            );
        });

        actions.appendChild(acknowledgeButton);
    }

    if (
        currentStatus === "NEW" ||
        currentStatus === "ACKNOWLEDGED"
    ) {
        const resolveButton = document.createElement("button");

        resolveButton.textContent = "Resolve";
        resolveButton.className = "resolve-alert-btn";

        resolveButton.style.padding = "7px 14px";
        resolveButton.style.border = "none";
        resolveButton.style.borderRadius = "5px";
        resolveButton.style.backgroundColor = "#198754";
        resolveButton.style.color = "white";
        resolveButton.style.cursor = "pointer";

        resolveButton.addEventListener("click", async () => {
            await updateAlertStatus(
                alert.id,
                "resolve",
                resolveButton
            );
        });

        actions.appendChild(resolveButton);
    }

    return actions;
}

// --------------------------------------------------
// Search and filter toolbar
// --------------------------------------------------

function createFilterToolbar(container) {
    let toolbar = document.getElementById("alertFiltersToolbar");

    if (toolbar) return toolbar;

    toolbar = document.createElement("div");

    toolbar.id = "alertFiltersToolbar";

    toolbar.style.display = "flex";
    toolbar.style.flexWrap = "wrap";
    toolbar.style.alignItems = "center";
    toolbar.style.gap = "12px";
    toolbar.style.margin = "18px 0";
    toolbar.style.padding = "15px";
    toolbar.style.background = "#f8fafc";
    toolbar.style.border = "1px solid #e2e8f0";
    toolbar.style.borderRadius = "12px";

    const search = document.createElement("input");

    search.id = "alertSearchInput";
    search.type = "search";
    search.placeholder = "Search service or error message...";
    search.setAttribute("aria-label", "Search alerts");

    search.style.flex = "2 1 230px";
    search.style.minWidth = "180px";

    const severityFilter = document.createElement("select");

    severityFilter.id = "alertSeverityFilter";
    severityFilter.setAttribute("aria-label", "Filter by severity");

    [
        ["ALL", "All Severities"],
        ["CRITICAL", "Critical"],
        ["ERROR", "Error"],
        ["WARNING", "Warning"],
        ["INFO", "Info"],
        ["HIGH", "High"],
        ["MEDIUM", "Medium"],
        ["LOW", "Low"]
    ].forEach(([value, label]) => {
        const option = document.createElement("option");

        option.value = value;
        option.textContent = label;

        severityFilter.appendChild(option);
    });

    const statusFilter = document.createElement("select");

    statusFilter.id = "alertStatusFilter";
    statusFilter.setAttribute("aria-label", "Filter by status");

    [
        ["ALL", "All Statuses"],
        ["NEW", "New"],
        ["ACKNOWLEDGED", "Acknowledged"],
        ["RESOLVED", "Resolved"]
    ].forEach(([value, label]) => {
        const option = document.createElement("option");

        option.value = value;
        option.textContent = label;

        statusFilter.appendChild(option);
    });

    const resetButton = document.createElement("button");

    resetButton.id = "resetAlertFilters";
    resetButton.type = "button";
    resetButton.textContent = "Reset Filters";

    resetButton.style.padding = "10px 16px";
    resetButton.style.border = "none";
    resetButton.style.borderRadius = "8px";
    resetButton.style.background = "#eef2ff";
    resetButton.style.color = "#4f46e5";
    resetButton.style.fontWeight = "700";
    resetButton.style.cursor = "pointer";

    [search, severityFilter, statusFilter].forEach(element => {
        element.style.padding = "11px 12px";
        element.style.border = "1px solid #dbe2ea";
        element.style.borderRadius = "8px";
        element.style.background = "#ffffff";
        element.style.color = "#334155";
        element.style.fontSize = "13px";
        element.style.boxSizing = "border-box";
    });

    search.addEventListener("input", renderFilteredAlerts);
    severityFilter.addEventListener("change", renderFilteredAlerts);
    statusFilter.addEventListener("change", renderFilteredAlerts);

    resetButton.addEventListener("click", () => {
        search.value = "";
        severityFilter.value = "ALL";
        statusFilter.value = "ALL";

        renderFilteredAlerts();
    });

    toolbar.append(
        search,
        severityFilter,
        statusFilter,
        resetButton
    );

    container.parentNode.insertBefore(toolbar, container);

    return toolbar;
}

// --------------------------------------------------
// Filter alert records
// --------------------------------------------------

function getFilteredAlerts() {
    const searchElement = document.getElementById("alertSearchInput");
    const severityElement = document.getElementById("alertSeverityFilter");
    const statusElement = document.getElementById("alertStatusFilter");

    const searchText = searchElement
        ? searchElement.value.trim().toLowerCase()
        : "";

    const selectedSeverity = severityElement
        ? severityElement.value
        : "ALL";

    const selectedStatus = statusElement
        ? statusElement.value
        : "ALL";

    return currentAlerts.filter(alert => {
        const title = String(
            alert.title || alert.service_name || ""
        ).toLowerCase();

        const message = String(
            alert.message || alert.description || ""
        ).toLowerCase();

        const service = String(
            alert.service_name || ""
        ).toLowerCase();

        const severity = String(
            alert.severity || alert.level || ""
        ).toUpperCase();

        const status = String(
            alert.status || "NEW"
        ).toUpperCase();

        const matchesSearch =
            !searchText ||
            title.includes(searchText) ||
            message.includes(searchText) ||
            service.includes(searchText);

        const matchesSeverity =
            selectedSeverity === "ALL" ||
            severity === selectedSeverity;

        const matchesStatus =
            selectedStatus === "ALL" ||
            status === selectedStatus;

        return (
            matchesSearch &&
            matchesSeverity &&
            matchesStatus
        );
    });
}

// --------------------------------------------------
// Render filtered alerts
// --------------------------------------------------

function renderFilteredAlerts() {
    const container =
        document.querySelector(".alert-list") ||
        document.getElementById("alertsContainer");

    if (!container) return;

    const alerts = getFilteredAlerts();

    container.innerHTML = "";

    if (!alerts.length) {
        const empty = document.createElement("div");

        empty.className = "alert-item alert-empty";

        const heading = document.createElement("strong");
        heading.textContent = "No matching alerts";

        const description = document.createElement("p");
        description.textContent =
            "Try changing your search or filter selections.";

        empty.append(heading, description);

        container.appendChild(empty);

        return;
    }

    alerts.forEach(alert => {
        const item = document.createElement("div");

        item.className = "alert-item";

        const severity = String(
            alert.severity || alert.level || ""
        ).toUpperCase();

        const indicator = document.createElement("span");

        indicator.className =
            "alert-indicator " +
            (
                severity === "CRITICAL" ||
                severity === "HIGH" ||
                severity === "ERROR"
                    ? "alert-red"
                    : severity.includes("WARN") ||
                      severity === "MEDIUM"
                        ? "alert-orange"
                        : "alert-green"
            );

        const text = document.createElement("div");

        const title = document.createElement("strong");

        title.textContent =
            alert.title ||
            alert.alert ||
            alert.name ||
            alert.severity ||
            "System Alert";

        const message = document.createElement("p");

        message.textContent =
            alert.message ||
            alert.description ||
            alert.root_cause ||
            alert.recommendation ||
            "An alert was detected by the monitoring system.";

        const metadata = createAlertMetadata(alert);
        metadata.style.color = "#94a3b8";
        metadata.style.fontSize = "11px";
        metadata.style.marginTop = "8px";

        const alertStatus = createAlertStatus(alert);
        const notificationStatus = createNotificationStatus(alert);

        text.append(
            title,
            message,
            metadata,
            alertStatus,
            notificationStatus
        );

        const actions = createAlertActions(alert);

        item.append(
            indicator,
            text,
            actions
        );

        container.appendChild(item);
    });
}

// --------------------------------------------------
// Update alert status through backend API
// --------------------------------------------------

async function updateAlertStatus(alertId, action, button) {
    if (!alertId) {
        window.alert("Alert ID is missing.");
        return;
    }

    const originalText = button.textContent;

    try {
        button.disabled = true;
        button.textContent = "Updating...";

        const response = await fetch(
            `${window.API_URL}/alerts/${alertId}/${action}`,
            {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json"
                }
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail || "Unable to update alert status."
            );
        }

        console.log("Alert status updated:", result);

        await loadAlerts();

    } catch (error) {
        console.error("Alert update failed:", error);

        window.alert(
            error.message || "Failed to update alert."
        );

        button.disabled = false;
        button.textContent = originalText;
    }
}

// --------------------------------------------------
// Load alerts from backend
// --------------------------------------------------

async function loadAlerts() {
    const container =
        document.querySelector(".alert-list") ||
        document.getElementById("alertsContainer");

    const notificationCount =
        document.getElementById("notificationCount");

    if (!container) return;

    try {
        const response = await fetch(
            `${window.API_URL}/alerts/database`
        );

        if (!response.ok) {
            throw new Error(
                `Alerts request failed with HTTP ${response.status}`
            );
        }

        const payload = await response.json();

        currentAlerts = normalizeAlertsResponse(payload);

        // Count only NEW alerts in the notification bell
        const unreadCount = currentAlerts.filter(alert =>
            String(alert.status || "NEW").toUpperCase() === "NEW"
        ).length;

        updateNotificationBadge(unreadCount);

        // Keep all alert totals and status cards unchanged
        updateAlertOverview(currentAlerts);

        createFilterToolbar(container);
        renderFilteredAlerts();

    } catch (error) {
        console.error("Alerts loading failed:", error);

        if (notificationCount) {
            notificationCount.textContent = "0";
            notificationCount.dataset.count = "0";
            notificationCount.style.display = "none";
        }

        container.innerHTML = "";

        const errorCard = document.createElement("div");

        errorCard.className = "alert-item alert-error";

        const heading = document.createElement("strong");
        heading.textContent = "Unable to load alerts";

        const description = document.createElement("p");
        description.textContent =
            error.message || "The backend could not be reached.";

        errorCard.append(heading, description);

        container.appendChild(errorCard);
    }
}

// --------------------------------------------------
// Automatic refresh
// --------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
    loadAlerts();

    setInterval(loadAlerts, 30000);
});