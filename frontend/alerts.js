
window.API_URL = window.API_URL || "http://127.0.0.1:8000";

function normalizeAlertsResponse(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.data)) return payload.data;
  if (payload && payload.data && Array.isArray(payload.data.alerts)) return payload.data.alerts;
  if (payload && Array.isArray(payload.alerts)) return payload.alerts;
  if (payload && payload.data && typeof payload.data === "object") return [payload.data];
  return [];
}

function updateNotificationBadge(count) {
  const badge = document.getElementById("notificationCount");
  if (!badge) return;

  const previous = Number(badge.dataset.count || badge.textContent || 0);

  badge.textContent = String(count);
  badge.dataset.count = String(count);

  if (count > previous) {
    badge.classList.remove("pulse");
    void badge.offsetWidth;
    badge.classList.add("pulse");
  }
}

async function loadAlerts() {
  const container = document.querySelector(".alert-list") ||
    document.getElementById("alertsContainer");

  if (container) {
    container.innerHTML = '<p class="loading-message">Loading alerts...</p>';
  }

  try {
    const response = await fetch(`${window.API_URL}/alerts`);

    if (!response.ok) {
      throw new Error(`Alerts request failed with HTTP ${response.status}`);
    }

    const payload = await response.json();
    const alerts = normalizeAlertsResponse(payload);

    updateNotificationBadge(alerts.length);

    if (!container) return;

    container.innerHTML = "";

    if (!alerts.length) {
      container.innerHTML =
        "<div class='alert-item alert-empty'><strong>No active alerts</strong><p>The monitoring system has not returned any alerts.</p></div>";
      return;
    }

    alerts.forEach((alert) => {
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
            : severity.includes("WARN") || severity === "MEDIUM"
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

      text.append(title, message);
      item.append(indicator, text);
      container.appendChild(item);
    });

  } catch (error) {
    console.error("Alerts loading failed:", error);

    const badge = document.getElementById("notificationCount");

    if (badge) {
      badge.textContent = "0";
      badge.dataset.count = "0";
    }

    if (container) {
      container.innerHTML =
        "<div class='alert-item alert-error'><strong>Unable to load alerts</strong><p>The backend could not be reached.</p></div>";
    }
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadAlerts();
  setInterval(loadAlerts, 30000);
});
