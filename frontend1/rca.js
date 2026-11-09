window.API_URL = window.API_URL || "http://127.0.0.1:8000";


function unwrapFindings(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.data)) return payload.data;
  if (payload && payload.data && Array.isArray(payload.data.findings)) return payload.data.findings;
  if (payload && Array.isArray(payload.findings)) return payload.findings;
  return [];
}

async function loadRCA() {
  const output = document.getElementById("analysisResult");
  const table = document.getElementById("incidentsBody");

  try {
    const response = await fetch(`${window.API_URL}/analyze`);
    if (!response.ok) {
      throw new Error(`RCA request failed: ${response.status}`);
    }

    const payload = await response.json();
    const result = payload?.data || payload || {};

    if (output) {
      output.hidden = false;
      output.innerHTML = `
        <h4>Latest diagnosis</h4>
        <p><strong>Root cause:</strong> ${result.root_cause || "Not available"}</p>
        <p><strong>Confidence:</strong> ${result.confidence ?? result.anomaly_detected ?? "-"}</p>
      `;
    }

    if (table) {
      table.innerHTML = "";
      const findings = unwrapFindings(payload);

      if (!findings.length) {
        table.innerHTML = '<tr><td colspan="5">No findings available</td></tr>';
        return;
      }

      findings.forEach((item) => {
        table.innerHTML += `
          <tr>
            <td>${item.incident ?? "Incident"}</td>
            <td>${item.service ?? item.service_name ?? "-"}</td>
            <td>${item.root_cause ?? "Not available"}</td>
            <td>${item.confidence ?? item.score ?? "-"}</td>
            <td>${item.created_at ?? item.time ?? "-"}</td>
          </tr>
        `;
      });
    }
  } catch (error) {
    console.error("RCA failed to load", error);
    if (output) {
      output.hidden = false;
      output.innerHTML = "<p>Unable to load RCA findings.</p>";
    }
    if (table) {
      table.innerHTML = '<tr><td colspan="5">Unable to load findings</td></tr>';
    }
  }
}

window.addEventListener("load", loadRCA);
