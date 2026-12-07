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

async function loadRCAPanel() {
  try {
    const response = await fetch(`${window.API_URL}/dashboard`);
    if (!response.ok) throw new Error(`Dashboard request failed: ${response.status}`);
    const payload = await response.json();
    const data = payload?.data || {};
    const reports = Array.isArray(data.reports) ? data.reports : [];
    const recommendations = Array.isArray(data.recommendations) ? data.recommendations : [];
    const latest = reports.length ? reports[reports.length - 1] : null;

    const rootCauseEl = document.getElementById("dashboardRootCause");
    const confidenceEl = document.getElementById("dashboardConfidence");
    const fillEl = document.getElementById("dashboardConfidenceFill");
    const modelEl = document.getElementById("dashboardModelName");
    const recEl = document.getElementById("dashboardRecommendation");

    if (latest) {
      if (rootCauseEl) rootCauseEl.textContent = latest.root_cause || latest.rootCause || "No RCA report loaded.";
      const conf = latest.confidence_score != null ? Number(latest.confidence_score) * 100 : 0;
      if (confidenceEl) confidenceEl.textContent = `${conf.toFixed(0)}%`;
      if (fillEl) fillEl.style.width = `${conf}%`;
      if (modelEl) modelEl.textContent = latest.model_name || latest.model || "Model not recorded";
    }
    if (recommendations.length && recEl) {
      const lastRec = recommendations[recommendations.length - 1];
      const recText = lastRec.recommendation || lastRec.message;
      if (recText && window.renderRecommendation) window.renderRecommendation(recEl, recText);
    }
  } catch (error) {
    console.error("RCA panel load failed", error);
  }
}

async function loadIncidentSelector() {
  const selector = document.getElementById("incidentSelector");
  if (!selector) return;
  try {
    const response = await fetch(`${window.API_URL}/incidents`);
    if (!response.ok) throw new Error(`Incidents request failed: ${response.status}`);
    const payload = await response.json();
    const data = payload?.data || {};
    const incidents = Array.isArray(data.incidents) ? data.incidents : (Array.isArray(data) ? data : []);
    if (!incidents.length) {
      ["Payment Service", "User Service", "Order Service", "Notification Service", "Inventory Service", "API Gateway"].forEach((name, i) => {
        const opt = document.createElement("option");
        opt.value = i + 1;
        opt.textContent = name;
        selector.appendChild(opt);
      });
      return;
    }
    incidents.forEach((inc) => {
      const opt = document.createElement("option");
      opt.value = inc.id ?? inc.incident_id ?? "";
      opt.textContent = inc.title || inc.name || `Incident ${inc.id ?? inc.incident_id ?? ""}`;
      selector.appendChild(opt);
    });
  } catch (error) {
    console.error("Incident selector load failed", error);
  }
}

document.addEventListener(
  "DOMContentLoaded",
  () => {
    loadDashboardSummary();
    loadAlerts();
    loadRCAPanel();
    loadIncidentSelector();
  }
);