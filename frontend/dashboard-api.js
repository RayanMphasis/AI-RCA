/*
 * Dashboard alert integration
 *
 * Requires dashboard-api.js to load before dashboard.js.
 * dashboard-api.js should define:
 *
 * window.RCA_API_URL = "http://127.0.0.1:8000";
 */

window.API_URL = window.API_URL || "http://127.0.0.1:8000";
window.RCA_API_URL = window.RCA_API_URL || window.API_URL;

async function loadAlerts() {
  const container = document.querySelector(
    ".alert-list"
  );

  const notificationCount =
    document.getElementById(
      "notificationCount"
    );

  if (!container) {
    console.warn(
      "Alert container '.alert-list' was not found."
    );

    return;
  }

  container.innerHTML = `
    <p class="loading-message">
      Loading alerts...
    </p>
  `;

  try {
    if (!window.RCA_API_URL) {
      throw new Error(
        "Backend API URL is not configured."
      );
    }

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

    const alerts = normalizeAlertsResponse(
      result
    );

    renderAlerts(
      container,
      alerts
    );

    if (notificationCount) {
      notificationCount.textContent =
        String(alerts.length);
    }
  } catch (error) {
    console.error(
      "Alerts loading failed:",
      error
    );

    if (notificationCount) {
      notificationCount.textContent = "0";
    }

    renderAlertsError(
      container,
      error.message
    );
  }
}


function normalizeAlertsResponse(result) {
  /*
   * Supported response formats:
   *
   * [ ... ]
   *
   * {
   *   success: true,
   *   data: [ ... ]
   * }
   *
   * {
   *   success: true,
   *   data: {
   *     alerts: [ ... ]
   *   }
   * }
   *
   * {
   *   alerts: [ ... ]
   * }
   *
   * {
   *   success: true,
   *   data: {
   *     alert: "...",
   *     severity: "High"
   *   }
   * }
   */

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


function renderAlerts(
  container,
  alerts
) {
  container.innerHTML = "";

  if (alerts.length === 0) {
    const emptyItem = document.createElement(
      "div"
    );

    emptyItem.className =
      "alert-item alert-empty";

    const title = document.createElement(
      "strong"
    );

    title.textContent = "No active alerts";

    const message = document.createElement(
      "p"
    );

    message.textContent =
      "The monitoring system has not returned any alerts.";

    emptyItem.appendChild(title);
    emptyItem.appendChild(message);
    container.appendChild(emptyItem);

    return;
  }

  alerts.forEach((alert) => {
    const alertElement =
      createAlertElement(alert);

    container.appendChild(alertElement);
  });
}


function createAlertElement(alert) {
  const alertElement = document.createElement(
    "div"
  );

  alertElement.className = "alert-item";

  const indicator = document.createElement(
    "span"
  );

  indicator.className =
    `alert-indicator ${getAlertColourClass(
      alert
    )}`;

  const content = document.createElement(
    "div"
  );

  const titleElement = document.createElement(
    "strong"
  );

  titleElement.textContent = getAlertTitle(
    alert
  );

  const messageElement = document.createElement(
    "p"
  );

  messageElement.textContent = getAlertMessage(
    alert
  );

  content.appendChild(titleElement);
  content.appendChild(messageElement);

  alertElement.appendChild(indicator);
  alertElement.appendChild(content);

  return alertElement;
}


function getAlertTitle(alert) {
  return (
    alert.title ||
    alert.alert ||
    alert.name ||
    alert.severity ||
    "System Alert"
  );
}


function getAlertMessage(alert) {
  return (
    alert.message ||
    alert.description ||
    alert.root_cause ||
    alert.recommendation ||
    "An alert was detected by the monitoring system."
  );
}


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


function renderAlertsError(
  container,
  errorMessage
) {
  container.innerHTML = "";

  const errorItem = document.createElement(
    "div"
  );

  errorItem.className =
    "alert-item alert-error";

  const title = document.createElement(
    "strong"
  );

  title.textContent =
    "Unable to load alerts";

  const message = document.createElement(
    "p"
  );

  message.textContent =
    errorMessage ||
    "The backend could not be reached.";

  errorItem.appendChild(title);
  errorItem.appendChild(message);
  container.appendChild(errorItem);
}

async function loadDashboardSummary() {
  const lastUpdated = document.getElementById("lastUpdated");
  const totalLogs = document.getElementById("totalLogs");
  const totalErrors = document.getElementById("totalErrors");
  const totalWarnings = document.getElementById("totalWarnings");
  const totalFindings = document.getElementById("totalFindings");
  const systemHealth = document.getElementById("systemHealthText");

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

    const data = payload?.data || {};
    const summary = data.summary || {};
    const logs = data.logs || [];

    const warningCount = logs.filter(
  (log) =>
    ["WARNING", "HIGH"].includes(
      String(
        log.severity || ""
      ).toUpperCase()
    )
).length;
    console.log("Warning Count:", warningCount);
    console.log("Error Count:", errorCount);
    const errorCount = logs.filter(
      (log) =>
        ["ERROR", "CRITICAL"].includes(
          String(
            log.severity || ""
          ).toUpperCase()
        )
    ).length;

    if (totalLogs) {
      totalLogs.textContent =
        summary.total_logs ??
        logs.length ??
        0;
    }

    if (totalErrors) {
      totalErrors.textContent =
        errorCount;
    }

    if (totalWarnings) {
      totalWarnings.textContent =
        warningCount;
    }

    if (totalFindings) {
      totalFindings.textContent =
        summary.total_reports ??
        data.total_reports ??
        0;
    }

    if (lastUpdated) {
      lastUpdated.textContent =
        `Last updated: ${new Date().toLocaleTimeString()}`;
    }

    if (systemHealth) {
      systemHealth.textContent =
        data.status?.system === "running"
          ? "System Healthy"
          : "System Running";
    }
  }
  catch (error) {
    console.error(
      "Dashboard summary failed to load",
      error
    );

    if (lastUpdated) {
      lastUpdated.textContent =
        "Failed to load dashboard data";
    }

    if (systemHealth) {
      systemHealth.textContent =
        "System status unavailable";
    }
  }
}

document.addEventListener(
  "DOMContentLoaded",
  () => {
    loadDashboardSummary();
    loadAlerts();
  }
);