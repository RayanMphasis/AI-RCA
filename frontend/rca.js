window.API_URL = window.API_URL || "http://127.0.0.1:8000";

function normalizeArrayResponse(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.data)) return payload.data;
  if (payload && payload.data && Array.isArray(payload.data.incidents)) return payload.data.incidents;
  if (payload && Array.isArray(payload.incidents)) return payload.incidents;
  if (payload && Array.isArray(payload.findings)) return payload.findings;
  if (payload && payload.data && Array.isArray(payload.data.findings)) return payload.data.findings;
  return [];
}

function formatAnomalyValue(value) {
  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }
  if (value === undefined || value === null || value === "") {
    return "-";
  }
  return String(value);
}

async function loadRCA() {
  const output = document.getElementById("analysisResult");
  const table = document.getElementById("incidentsBody");

  try {
    const analyzeResponse = await fetch(`${window.API_URL}/analyze`);
    if (!analyzeResponse.ok) {
      throw new Error(`RCA request failed: ${analyzeResponse.status}`);
    }

    const analyzePayload = await analyzeResponse.json();
    const analysis = analyzePayload?.data || analyzePayload || {};

    if (output) {
      output.hidden = false;
      output.innerHTML = `
        <h4>Latest diagnosis</h4>
        <p><strong>Root cause:</strong> ${analysis.root_cause || "Not available"}</p>
        <p><strong>Anomaly detected:</strong> ${formatAnomalyValue(analysis.anomaly_detected ?? analysis.confidence ?? "-")}</p>
      `;
    }

    if (table) {
      table.innerHTML = "";
      const incidentsResponse = await fetch(`${window.API_URL}/incidents`);
      if (!incidentsResponse.ok) {
        throw new Error(`Incidents request failed: ${incidentsResponse.status}`);
      }

      const incidentsPayload = await incidentsResponse.json();
      const incidents = normalizeArrayResponse(incidentsPayload);

      if (!incidents.length) {
        table.innerHTML = '<tr><td colspan="5">No findings available</td></tr>';
        return;
      }

      incidents.slice(0, 25).forEach((item) => {
        table.innerHTML += `
          <tr>
            <td>${item.id ?? item.incident ?? "Incident"}</td>
            <td>${item.service ?? item.service_name ?? "-"}</td>
            <td>${item.root_cause ?? "Not available"}</td>
            <td>${item.severity ?? item.confidence ?? item.score ?? "-"}</td>
            <td>${item.created_at ?? item.created ?? item.time ?? "-"}</td>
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

const analyzeButton = document.getElementById("analyzeIncident");
if (analyzeButton) {
  analyzeButton.addEventListener("click", async () => {
    const service = document.getElementById("incidentService")?.value || "Payment Service";
    const message = document.getElementById("incidentMessage")?.value?.trim() || "Database connection timeout";

    try {
      const incidentPayload = {
        service_name: service.toLowerCase().replace(/\s+/g, "-"),
        severity: "High",
        root_cause: message,
        status: "OPEN"
      };

      const createResponse = await fetch(`${window.API_URL}/incidents`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json"
        },
        body: JSON.stringify(incidentPayload)
      });

      if (!createResponse.ok) {
        const errorText = await createResponse.text();
        throw new Error(`Incident creation failed (${createResponse.status}): ${errorText}`);
      }

      const createResult = await createResponse.json();
      const incident = createResult?.data?.incident || createResult?.incident || null;

      if (!incident || !incident.id) {
        throw new Error("No incident was returned from the backend.");
      }

      const analysisResponse = await fetch(`${window.API_URL}/incidents/${incident.id}/analyze`, {
        method: "POST",
        headers: {
          Accept: "application/json"
        }
      });

      if (!analysisResponse.ok) {
        const errorText = await analysisResponse.text();
        throw new Error(`Analysis failed (${analysisResponse.status}): ${errorText}`);
      }

      const analysisResult = await analysisResponse.json();
      const report = analysisResult?.data?.report || analysisResult?.report || analysisResult?.data || {};
      const output = document.getElementById("analysisResult");

      if (output) {
        output.hidden = false;
        output.innerHTML = `
          <h4>Latest diagnosis</h4>
          <p><strong>Root cause:</strong> ${report.root_cause || "Not available"}</p>
          <p><strong>Confidence:</strong> ${report.confidence_score ?? "-"}</p>
          <p><strong>Recommendation:</strong> ${report.recommendation || "No recommendation provided."}</p>
        `;
      }

      await loadRCA();
    } catch (error) {
      console.error("Analyze incident failed:", error);
      const output = document.getElementById("analysisResult");
      if (output) {
        output.hidden = false;
        output.innerHTML = `
          <h4>Latest diagnosis</h4>
          <p>Unable to analyze the selected incident.</p>
          <p>${error.message || "Please try again."}</p>
        `;
      }
    }
  });
}

const refreshButton = document.getElementById("refreshIncidents");
if (refreshButton) {
  refreshButton.addEventListener("click", loadRCA);
}
