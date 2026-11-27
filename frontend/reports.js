window.API_URL = window.API_URL || "http://127.0.0.1:8000";

async function loadReports() {
  const container = document.getElementById("reportContainer");
  if (!container) return;

  try {
    const response = await fetch(`${window.API_URL}/reports`);
    if (!response.ok) {
      throw new Error(`Reports request failed: ${response.status}`);
    }

    const payload = await response.json();
    const reports = Array.isArray(payload) ? payload : payload?.data ?? [];

    container.innerHTML = "";
    if (!reports.length) {
      container.innerHTML = "<p>No reports available.</p>";
      return;
    }

    reports.forEach((report) => {
      container.innerHTML += `
        <div class="report-card">
          <h3>${report.name || report.title || "Report"}</h3>
          <p>${report.created_at || report.date || "-"}</p>
          <button type="button">Download</button>
        </div>
      `;
    });
  } catch (error) {
    console.error("Reports failed to load", error);
    container.innerHTML = "<p>Unable to load reports.</p>";
  }
}

window.addEventListener("load", loadReports);

document.addEventListener("DOMContentLoaded", () => {
  const generateReportBtn = document.getElementById("generateReportBtn");
  generateReportBtn.addEventListener("click", async () => {
    const logIdInput = document.getElementById("message").value.trim();
    if (!logIdInput) {
      alert("Please enter a log ID.");
      return;
    }
    try {
const response = await fetch(
         `${window.API_URL}/incidents/${encodeURIComponent(logIdInput)}/report`
       );
       if (!response.ok) {
         throw new Error("Unable to generate the report.");
       }
        const payload = await response.json();
        const reportData = payload?.data?.report || payload?.data || payload;
        renderGeneratedReport(reportData);
     } catch (error) {
       console.error("Report generation failed", error);
     }
  });
});

function renderGeneratedReport(report) {
  const container = document.getElementById("generatedReportContainer");
  if (!container) return;

  const fields = [
    ["Log ID", report.log_id || report.id || "-"],
    ["Root Cause", report.root_cause || report.rootCause || "Not available"],
    ["Severity", report.severity || "-"],
    ["Confidence", report.confidence_score != null ? `${(Number(report.confidence_score) * 100).toFixed(0)}%` : "-"],
    ["Model", report.model_name || report.model || "-"],
    ["Recommendation", report.recommendation || "No recommendation available"],
    ["Generated At", report.created_at || report.generated_at || new Date().toISOString()]
  ];

  const rows = fields
    .map(
      ([label, value]) => `
        <div class="report-field">
          <strong>${label}:</strong>
          <span>${value}</span>
        </div>`
    )
    .join("");

  container.innerHTML = `
    <div class="report-card generated">
      <h3>${report.name || report.title || "Generated Report"}</h3>
      <div class="report-fields">${rows}</div>
      <div class="report-chart">
        <canvas id="reportConfidenceChart" height="120"></canvas>
      </div>
      <button type="button" class="download-btn" onclick="window.print()">Print Report</button>
    </div>
  `;
  container.scrollIntoView({ behavior: "smooth" });

  const ctx = document.getElementById("reportConfidenceChart");
  if (ctx && typeof Chart !== "undefined") {
    const conf = report.confidence_score != null ? Number(report.confidence_score) * 100 : 0;
    new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: ["Confidence", "Remaining"],
        datasets: [{ data: [conf, 100 - conf], backgroundColor: ["#4f46e5", "#e5eaf2"] }]
      },
      options: { responsive: true, plugins: { legend: { position: "bottom" } } }
    });
  }
}
