const navLinks = document.querySelectorAll(".nav-link");

navLinks.forEach((link) => {
  link.addEventListener("click", (event) => {
    event.preventDefault();

    navLinks.forEach((item) => {
      item.classList.remove("active");
    });

    link.classList.add("active");
  });
});
/* ---------- Log Level Trend Chart ---------- */

const trendCanvas = document.getElementById("logTrendChart");

if (trendCanvas && typeof Chart !== "undefined") {
  new Chart(trendCanvas, {
    type: "line",

    data: {
      labels: [
        "00:00", "02:00", "04:00", "06:00",
        "08:00", "10:00", "12:00", "14:00",
        "16:00", "18:00", "20:00", "22:00"
      ],

      datasets: [
        {
          label: "Error",
          data: [72, 95, 83, 128, 115, 139, 121, 184, 132, 110, 128, 105],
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
          data: [42, 48, 39, 58, 51, 68, 61, 83, 56, 48, 63, 52],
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
          data: [25, 33, 28, 38, 31, 44, 35, 52, 29, 24, 37, 30],
          borderColor: "#2878ee",
          backgroundColor: "rgba(40, 120, 238, 0.08)",
          fill: true,
          tension: 0.4,
          pointRadius: 2,
          pointHoverRadius: 5,
          borderWidth: 2
        }
      ]
    },

    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: {
        mode: "index",
        intersect: false
      },

      plugins: {
        legend: {
          display: false
        },

        tooltip: {
          backgroundColor: "#17233b",
          padding: 12,
          cornerRadius: 8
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
            color: "#7b879b",
            font: {
              size: 10
            },
            maxRotation: 0,
            autoSkip: true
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
            color: "#7b879b",
            font: {
              size: 10
            },
            maxTicksLimit: 6
          }
        }
      }
    }
  });
}


/* ---------- Logs by Service Doughnut Chart ---------- */

const serviceCanvas = document.getElementById("serviceChart");

if (serviceCanvas && typeof Chart !== "undefined") {
  new Chart(serviceCanvas, {
    type: "doughnut",

    data: {
      labels: [
        "Payment Service",
        "User Service",
        "Order Service",
        "Notification Service",
        "Inventory Service",
        "Others"
      ],

      datasets: [
        {
          data: [32, 24, 18, 12, 8, 6],

          backgroundColor: [
            "#ef4444",
            "#2878ee",
            "#19a974",
            "#7950e8",
            "#f59e0b",
            "#94a3b8"
          ],

          borderColor: "#ffffff",
          borderWidth: 2,
          hoverOffset: 7
        }
      ]
    },

    options: {
      responsive: true,
      maintainAspectRatio: true,
      cutout: "68%",

      plugins: {
        legend: {
          display: false
        },

        tooltip: {
          backgroundColor: "#17233b",
          padding: 12,
          cornerRadius: 8,

          callbacks: {
            label: function (context) {
              return ` ${context.label}: ${context.raw}%`;
            }
          }
        }
      }
    }
  });
}

/* ---------- Expand recent logs ---------- */

const viewAllLogsButton = document.getElementById("viewAllLogs");
const recentLogsBody = document.getElementById("recentLogsBody");

const additionalLogs = [
  {
    time: "10:34:18",
    level: "WARNING",
    service: "Inventory Service",
    message: "Response time above threshold"
  },
  {
    time: "10:32:41",
    level: "INFO",
    service: "API Gateway",
    message: "Health check completed"
  },
  {
    time: "10:30:06",
    level: "ERROR",
    service: "Payment Service",
    message: "Retry limit exceeded"
  }
];

if (viewAllLogsButton && recentLogsBody) {
  viewAllLogsButton.addEventListener("click", () => {
    const isExpanded =
      viewAllLogsButton.dataset.expanded === "true";

    if (!isExpanded) {
      additionalLogs.forEach((log) => {
        const row = document.createElement("tr");

        const timeCell = document.createElement("td");
        timeCell.textContent = log.time;

        const levelCell = document.createElement("td");
        const badge = document.createElement("span");
        badge.className = `severity ${log.level.toLowerCase()}`;
        badge.textContent = log.level;
        levelCell.appendChild(badge);

        const serviceCell = document.createElement("td");
        serviceCell.textContent = log.service;

        const messageCell = document.createElement("td");
        messageCell.textContent = log.message;

        row.append(
          timeCell,
          levelCell,
          serviceCell,
          messageCell
        );

        recentLogsBody.appendChild(row);
      });

      viewAllLogsButton.dataset.expanded = "true";
      viewAllLogsButton.innerHTML =
        'Show Less <i class="fa-solid fa-arrow-up"></i>';
    } else {
      additionalLogs.forEach(() => {
        recentLogsBody.deleteRow(-1);
      });

      viewAllLogsButton.dataset.expanded = "false";
      viewAllLogsButton.innerHTML =
        'View All <i class="fa-solid fa-arrow-right"></i>';
    }
  });
}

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
    console.log("Testing AI-RCA backend connection...");

    try {
        const data = await apiGet("/dashboard");

        console.log("Backend connected successfully!");
        console.log("Dashboard data:", data);

        alert("AI-RCA backend connected successfully!");
    } catch (error) {
        console.error("Backend connection failed:", error.message);

        alert("Backend connection failed. Check the backend terminal.");
    }
});
