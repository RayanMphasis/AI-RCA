const API_URL = "http://127.0.0.1:8001";

function unwrapReports(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.data)) return payload.data;
  if (payload && payload.data && Array.isArray(payload.data.reports)) return payload.data.reports;
  if (payload && Array.isArray(payload.reports)) return payload.reports;
  return [];
}

async function loadReports() {
  const container = document.getElementById("reportContainer");
  if (!container) return;

  try {
    const response = await fetch(`${API_URL}/reports`);
    if (!response.ok) {
      throw new Error(`Reports request failed: ${response.status}`);
    }

    const payload = await response.json();
    const reports = unwrapReports(payload);

    container.innerHTML = "";
    reports.forEach((report) => {
      container.innerHTML += `
        <div class="report-card">
          <h3>${report.name ?? "Report"}</h3>
          <p>${report.date ?? report.created_at ?? "-"}</p>
          <button>Download</button>
        </div>
      `;
    });
  } catch (error) {
    console.error("Reports failed to load", error);
    container.innerHTML = "<p>Failed to load reports.</p>";
  }
}

window.addEventListener("load", loadReports);