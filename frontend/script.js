const navLinks = document.querySelectorAll(".nav-link");

navLinks.forEach((link) => {
  link.addEventListener("click", () => {
    navLinks.forEach((item) => {
      item.classList.toggle("active", item === link);
    });
  });
});

function normalizeLevel(level) {
  const value = String(level ?? "INFO").trim().toUpperCase();

  if (["CRITICAL", "ERROR", "SEVERE", "FATAL"].includes(value)) {
    return "ERROR";
  }

  if (["WARNING", "WARN"].includes(value)) {
    return "WARNING";
  }

  return "INFO";
}

function formatTime(value) {
  if (!value) return "--";

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  });
}

function getLogEntries(payload) {
  if (!payload) return [];

  const root = payload.data ?? payload;
  const logs = Array.isArray(root) ? root : Array.isArray(root.logs) ? root.logs : [];

  return logs.filter(Boolean);
}

function renderRecentLogs(payload) {
  const logRows = getLogEntries(payload);
  const tbody = document.getElementById("recentLogsBody");

  if (!tbody) return;

  tbody.innerHTML = "";

  if (!logRows.length) {
    tbody.innerHTML = '<tr><td colspan="4">No logs available.</td></tr>';
    return;
  }

  logRows.slice(0, 6).forEach((log) => {
    const row = document.createElement("tr");
    const timeCell = document.createElement("td");
    const levelCell = document.createElement("td");
    const badge = document.createElement("span");
    const serviceCell = document.createElement("td");
    const messageCell = document.createElement("td");

    timeCell.textContent = formatTime(log.timestamp || log.created_at || log.time);

    badge.className = `severity ${normalizeLevel(log.level ?? log.severity).toLowerCase()}`;
    badge.textContent = (log.level ?? log.severity ?? "INFO").toUpperCase();
    levelCell.appendChild(badge);

    serviceCell.textContent = log.service ?? log.service_name ?? "Unknown";
    messageCell.textContent = log.message ?? "-";

    row.append(timeCell, levelCell, serviceCell, messageCell);
    tbody.appendChild(row);
  });
}

function renderSystemStatus(payload) {
  const container = document.querySelector(".service-status-list") || document.getElementById("serviceStatusList");

  if (!container) return;

  const status = payload?.data?.status || payload?.status || {
    system: "running",
    rca_engine: "active",
    database: "sqlite",
    log_monitoring: "active"
  };

  const entries = [
    { label: "System", value: status.system || "running" },
    { label: "RCA Engine", value: status.rca_engine || "active" },
    { label: "Database", value: status.database || "sqlite" },
    { label: "Log Monitor", value: status.log_monitoring || "active" }
  ];

  container.innerHTML = "";

  entries.forEach(({ label, value }) => {
    const row = document.createElement("div");
    row.className = "service-status-row";

    const serviceName = document.createElement("div");
    serviceName.className = "service-name";
    serviceName.innerHTML = `<span class="status-dot ${value === "running" || value === "active" ? "healthy-dot" : value === "warning" ? "warning-dot" : "degraded-dot"}"></span><span>${label}</span>`;

    const statusLabel = document.createElement("span");
    statusLabel.className = `status-label ${value === "running" || value === "active" ? "healthy" : value === "warning" ? "warning" : "degraded"}`;
    statusLabel.textContent = value === "running" || value === "active" ? "Healthy" : value === "warning" ? "Warning" : "Degraded";

    row.append(serviceName, statusLabel);
    container.appendChild(row);
  });
}

function buildTrendChartData(payload) {
  const logs = getLogEntries(payload);
  const labels = Array.from({ length: 24 }, (_, index) => `${String(index).padStart(2, "0")}:00`);
  const hourMap = {
    ERROR: new Array(24).fill(0),
    WARNING: new Array(24).fill(0),
    INFO: new Array(24).fill(0)
  };

  logs.forEach((log) => {
    const timestamp = log.timestamp || log.created_at || log.time;
    if (!timestamp) return;

    const date = new Date(timestamp);
    if (Number.isNaN(date.getTime())) return;

    const hour = date.getHours();
    const severity = normalizeLevel(log.level ?? log.severity);
    if (hourMap[severity]) {
      hourMap[severity][hour] += 1;
    }
  });

  return {
    labels,
    datasets: [
      {
        label: "Error",
        data: hourMap.ERROR,
        borderColor: "#ef4444",
        backgroundColor: "rgba(239, 68, 68, 0.12)",
        fill: true,
        tension: 0.4,
        pointRadius: 2,
        pointHoverRadius: 5,
        borderWidth: 2
      },
      {
        label: "Warning",
        data: hourMap.WARNING,
        borderColor: "#f59e0b",
        backgroundColor: "rgba(245, 158, 11, 0.10)",
        fill: true,
        tension: 0.4,
        pointRadius: 2,
        pointHoverRadius: 5,
        borderWidth: 2
      },
      {
        label: "Info",
        data: hourMap.INFO,
        borderColor: "#2878ee",
        backgroundColor: "rgba(40, 120, 238, 0.08)",
        fill: true,
        tension: 0.4,
        pointRadius: 2,
        pointHoverRadius: 5,
        borderWidth: 2
      }
    ]
  };
}

function buildServiceChartData(payload) {
  const logs = getLogEntries(payload);
  const serviceCounts = {};

  logs.forEach((log) => {
    const serviceName = log.service ?? log.service_name ?? "Unknown";
    serviceCounts[serviceName] = (serviceCounts[serviceName] || 0) + 1;
  });

  const labels = Object.keys(serviceCounts);
  const values = Object.values(serviceCounts);
  const colors = ["#ef4444", "#2878ee", "#19a974", "#7950e8", "#f59e0b", "#94a3b8", "#0ea5e9", "#f97316"];

  return {
    labels: labels.length ? labels : ["No logs"],
    values: values.length ? values : [1],
    colors: labels.length ? colors.slice(0, labels.length) : ["#94a3b8"]
  };
}

function renderCharts(payload) {
  if (typeof Chart === "undefined") return;

  const trendCanvas = document.getElementById("logTrendChart");
  const serviceCanvas = document.getElementById("serviceChart");

  if (trendCanvas) {
    if (!window.dashboardCharts) window.dashboardCharts = {};
    if (window.dashboardCharts.trend) {
      window.dashboardCharts.trend.destroy();
    }

    window.dashboardCharts.trend = new Chart(trendCanvas, {
      type: "line",
      data: buildTrendChartData(payload),
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: { legend: { display: false }, tooltip: { backgroundColor: "#17233b", padding: 12, cornerRadius: 8 } },
        scales: {
          x: { grid: { display: false }, border: { display: false }, ticks: { color: "#7b879b", font: { size: 10 }, maxRotation: 0, autoSkip: true } },
          y: { beginAtZero: true, border: { display: false }, grid: { color: "#edf0f5" }, ticks: { color: "#7b879b", font: { size: 10 }, maxTicksLimit: 6 } }
        }
      }
    });
  }

  if (serviceCanvas) {
    const { labels, values, colors } = buildServiceChartData(payload);
    const centerValue = document.querySelector(".doughnut-center strong") || document.getElementById("serviceLogCount");
    const legend = document.querySelector(".service-legend") || document.getElementById("serviceLegend");
    const totalLogs = values.reduce((sum, value) => sum + value, 0);

    if (centerValue) {
      centerValue.textContent = totalLogs;
    }

    if (legend) {
      const rows = labels.map((label, index) => `<div class="legend-row"><span class="legend-swatch" style="background:${colors[index]}"></span><span>${label}</span><strong>${values[index]}</strong></div>`).join("");
      legend.innerHTML = rows || '<p>No service data available.</p>';
    }

    if (!window.dashboardCharts) window.dashboardCharts = {};
    if (window.dashboardCharts.service) {
      window.dashboardCharts.service.destroy();
    }

    window.dashboardCharts.service = new Chart(serviceCanvas, {
      type: "doughnut",
      data: {
        labels,
        datasets: [{ data: values, backgroundColor: colors, borderColor: "#ffffff", borderWidth: 2, hoverOffset: 7 }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: true,
        cutout: "68%",
        plugins: { legend: { display: false }, tooltip: { backgroundColor: "#17233b", padding: 12, cornerRadius: 8, callbacks: { label: function (context) { return ` ${context.label}: ${context.raw}`; } } } }
      }
    });
  }
}

window.renderDashboardData = function (payload) {
  const logs = getLogEntries(payload);
  renderRecentLogs(payload);
  renderSystemStatus(payload);
  renderCharts(payload);

  if (!logs.length) {
    const empty = document.querySelector(".doughnut-center strong");
    if (empty) empty.textContent = "0";
  }
};

/* ---------- Top Error Messages Chart ---------- */

const errorCanvas = document.getElementById("errorMessagesChart");

if (errorCanvas && typeof Chart !== "undefined") {
  new Chart(errorCanvas, {
    type: "bar",

    data: {
      labels: [
        "DB Timeout",
        "503 Error",
        "Pool Exhausted",
        "Memory",
        "API Delay"
      ],

      datasets: [{
        label: "Occurrences",
        data: [85, 64, 48, 35, 22],

        backgroundColor: [
          "#ef4444",
          "#f97373",
          "#f59e0b",
          "#7950e8",
          "#2878ee"
        ],

        borderRadius: 5,
        borderSkipped: false,
        barThickness: 19
      }]
    },

    options: {
      responsive: true,
      maintainAspectRatio: false,

      plugins: {
        legend: {
          display: false
        },

        tooltip: {
          backgroundColor: "#17233b",
          padding: 10,
          callbacks: {
            label: (context) =>
              ` ${context.raw} occurrences`
          }
        }
      },

      scales: {
        x: {
          grid: {
            display: false
          },
          border: {
            display: false
          },
          ticks: {
            color: "#78849a",
            font: {
              size: 9
            },
            maxRotation: 35,
            minRotation: 0
          }
        },

        y: {
          beginAtZero: true,
          border: {
            display: false
          },
          grid: {
            color: "#edf0f5"
          },
          ticks: {
            color: "#78849a",
            precision: 0,
            font: {
              size: 10
            }
          }
        }
      }
    }
  });
}


/* ---------- Demo RCA Interaction ---------- */

/*const analyzeButton = document.getElementById("analyzeIncident");
const analysisResult = document.getElementById("analysisResult");

if (analyzeButton && analysisResult) {
  analyzeButton.addEventListener("click", () => {
    analysisResult.hidden = false;

    analysisResult.replaceChildren();

    const heading = document.createElement("strong");
    heading.textContent = "Demo Analysis Summary";

    const message = document.createElement("p");
    message.textContent =
      "The sample logs suggest a possible database connection pool " +
      "issue affecting the Payment Service. Review connection usage, " +
      "connection release handling, database latency, and timeout " +
      "configuration before confirming the root cause.";

    const note = document.createElement("p");
    note.textContent =
      "This is a demonstration using predefined sample data. " +
      "No AI model or backend analysis has been called.";

    analysisResult.append(heading, message, note);

    analyzeButton.innerHTML =
      '<i class="fa-solid fa-check"></i> Demo Analysis Shown';
  });
}
document.addEventListener("DOMContentLoaded", async () => {
    try {
        const data = await apiGet("/dashboard");
        console.log("AI-RCA dashboard data:", data);
    } catch (error) {
        console.error("Dashboard connection failed:", error.message);
    }
});*/



document.addEventListener("DOMContentLoaded", async () => {
    console.log("AI-RCA frontend loaded");

    try {
        const response = await fetch("http://127.0.0.1:8001/status");
        if (!response.ok) {
            throw new Error(`Status check failed: ${response.status}`);
        }
        const data = await response.json();
        console.log("Backend connected successfully!", data);
    } catch (error) {
        console.warn("Backend status check skipped or unavailable:", error.message);
    }
});
