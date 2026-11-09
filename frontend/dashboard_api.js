const API_URL = "http://127.0.0.1:8001";

function unwrapArray(payload, key) {
  if (Array.isArray(payload)) {
    return payload;
  }

  if (payload && Array.isArray(payload.data)) {
    return payload.data;
  }

  if (key && payload && Array.isArray(payload[key])) {
    return payload[key];
  }

  if (payload && payload.data && key && Array.isArray(payload.data[key])) {
    return payload.data[key];
  }

  return [];
}

function getDashboardPayload(payload) {
  if (!payload) return {};
  if (payload.data && typeof payload.data === "object" && !Array.isArray(payload.data)) {
    return payload.data;
  }
  return payload;
}

function getDashboardSummary(payload) {
  const data = getDashboardPayload(payload);
  if (data.summary && typeof data.summary === "object") {
    return data.summary;
  }
  return data;
}

function getDashboardStatus(payload) {
  const data = getDashboardPayload(payload);
  return data.status || {};
}

function getDashboardLogs(payload) {
  const data = getDashboardPayload(payload);
  return unwrapArray(data.logs || payload || [], "logs");
}

async function loadDashboard() {
  const lastUpdatedText = document.getElementById("lastUpdated");

  try {
    const response = await fetch(`${API_URL}/dashboard`);

    if (!response.ok) {
      throw new Error(`Dashboard request failed: ${response.status}`);
    }

    const payload = await response.json();
    const summary = getDashboardSummary(payload);
    const status = getDashboardStatus(payload);
    const logs = getDashboardLogs(payload);

    const totalLogs = document.getElementById("totalLogs");
    const totalErrors = document.getElementById("totalErrors");
    const totalWarnings = document.getElementById("totalWarnings");
    const totalFindings = document.getElementById("totalFindings");

    if (totalLogs) {
      totalLogs.innerText = summary.total_logs ?? summary.totalLogs ?? logs.length ?? 0;
    }

    if (totalErrors) {
      totalErrors.innerText = summary.total_errors ?? summary.totalErrors ?? 0;
    }

    if (totalWarnings) {
      totalWarnings.innerText = summary.total_warnings ?? summary.totalWarnings ?? 0;
    }

    if (totalFindings) {
      totalFindings.innerText = summary.total_incidents ?? summary.totalFindings ?? summary.total_reports ?? summary.totalReports ?? 0;
    }

    if (window.renderDashboardData) {
      window.renderDashboardData(payload, status, logs);
    }

    if (lastUpdatedText) {
      lastUpdatedText.innerText = "Dashboard Updated Successfully";
    }
  } catch (error) {
    console.error("Dashboard failed to load", error);

    if (lastUpdatedText) {
      lastUpdatedText.innerText = "Failed to load dashboard data";
    }
  }
}

async function loadLogs() {
  const table = document.getElementById("logsTableBody") || document.getElementById("allLogsBody");
  if (!table) return;

  try {
    const response = await fetch(`${API_URL}/logs`);

    if (!response.ok) {
      throw new Error(`Logs request failed: ${response.status}`);
    }

    const payload = await response.json();
    const logs = unwrapArray(payload, "logs");

    table.innerHTML = "";

    if (!logs.length) {
      table.innerHTML = "<tr><td colspan='4'>No logs found.</td></tr>";
      return;
    }

    logs.slice(0, 20).forEach((log) => {
      table.innerHTML += `
        <tr>
          <td>${log.id ?? "-"}</td>
          <td>${log.service ?? log.service_name ?? "-"}</td>
          <td>${log.level ?? log.severity ?? "-"}</td>
          <td>${log.message ?? "-"}</td>
        </tr>
      `;
    });
  } catch (error) {
    console.error("Logs failed to load", error);
    table.innerHTML = "<tr><td colspan='4'>Failed to load logs.</td></tr>";
  }
}

async function loadRCA() {
  const list = document.getElementById("rcaList");
  if (!list) return;

  list.innerHTML = "";

  try {
    const response = await fetch(`${API_URL}/incidents`);

    if (!response.ok) {
      throw new Error(`RCA request failed: ${response.status}`);
    }

    const payload = await response.json();
    const incidents = payload?.data ?? payload?.incidents ?? [];

    if (Array.isArray(incidents) && incidents.length) {
      incidents.slice(0, 3).forEach((item) => {
        const rootCause = item.root_cause ?? item.rootCause ?? "No detail available";
        list.innerHTML += `<li>${rootCause}</li>`;
      });
    } else {
      list.innerHTML = "";
    }
  } catch (error) {
    console.error("RCA failed to load", error);
    list.innerHTML = "";
  }
}

window.addEventListener("load", () => {
  loadDashboard();
  loadLogs();
  loadRCA();

  const lastUpdatedText = document.getElementById("lastUpdated");
  if (lastUpdatedText) {
    lastUpdatedText.textContent = "Dashboard Updated Successfully";
  }
});
