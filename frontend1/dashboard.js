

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
      "Alert container was not found."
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
    const alerts = normalizeAlertsResponse(result);

    renderAlerts(container, alerts);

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


function renderAlerts(container, alerts) {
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
      "No alerts were returned by the backend.";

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
  const alertElement =
    document.createElement("div");

  alertElement.className = "alert-item";

  const indicator =
    document.createElement("span");

  indicator.className =
    `alert-indicator ${getAlertColourClass(
      alert
    )}`;

  const content =
    document.createElement("div");

  const titleElement =
    document.createElement("strong");

  titleElement.textContent =
    alert.title ||
    alert.alert ||
    alert.name ||
    alert.severity ||
    "System Alert";

  const messageElement =
    document.createElement("p");

  messageElement.textContent =
    alert.message ||
    alert.description ||
    alert.root_cause ||
    alert.recommendation ||
    "Monitoring alert detected.";

  content.appendChild(titleElement);
  content.appendChild(messageElement);

  alertElement.appendChild(indicator);
  alertElement.appendChild(content);

  return alertElement;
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

  const errorItem =
    document.createElement("div");

  errorItem.className =
    "alert-item alert-error";

  const title =
    document.createElement("strong");

  title.textContent =
    "Unable to load alerts";

  const message =
    document.createElement("p");

  message.textContent =
    errorMessage ||
    "The backend could not be reached.";

  errorItem.appendChild(title);
  errorItem.appendChild(message);
  container.appendChild(errorItem);
}


document.addEventListener(
  "DOMContentLoaded",
  loadAlerts
);