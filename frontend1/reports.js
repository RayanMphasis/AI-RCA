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