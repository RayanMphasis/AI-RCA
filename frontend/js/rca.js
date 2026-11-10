const API_URL = "http://127.0.0.1:8000";

function getPayloadData(payload) {
  if (!payload) return {};

  if (payload.data !== undefined && payload.data && typeof payload.data === "object" && !Array.isArray(payload.data)) {
    if (payload.data.report) return payload.data.report;
    if (payload.data.analysis) return payload.data.analysis;
    return payload.data;
  }

  if (payload.report) return payload.report;
  if (payload.analysis) return payload.analysis;

  return payload;
}

function unwrapIncidents(payload) {
  const data = getPayloadData(payload);

  if (Array.isArray(data)) return data;
  if (Array.isArray(data.incidents)) return data.incidents;
  if (Array.isArray(data.findings)) return data.findings;
  if (Array.isArray(payload?.incidents)) return payload.incidents;
  return [];
}

async function loadRCA() {
  try {
    const response = await fetch(`${API_URL}/analyze`);
    if (!response.ok) {
      throw new Error(`RCA request failed: ${response.status}`);
    }
  } catch (error) {
    console.error("RCA backend connection failed", error);
  }
}

async function loadFindings() {
  const table = document.getElementById("incidentsBody");
  if (!table) return;

  try {
    const response = await fetch(`${API_URL}/incidents`);
    if (!response.ok) {
      throw new Error(`Incidents request failed: ${response.status}`);
    }

    const result = await response.json();
    const incidents = unwrapIncidents(result);

    table.innerHTML = "";

    if (!incidents.length) {
      table.innerHTML = "<tr><td colspan='5'>No findings available.</td></tr>";
      return;
    }

    table.innerHTML = incidents
      .map((item) => {
        const id = item.id ?? "";
        const service = item.service ?? item.service_name ?? "";
        const rootCause = item.root_cause ?? "";
        const severity = item.severity ?? "";
        const created = item.created_at ?? item.created ?? "";

        return `
          <tr>
            <td>${id}</td>
            <td>${service}</td>
            <td>${rootCause}</td>
            <td>${severity}</td>
            <td>${created}</td>
          </tr>
        `;
      })
      .join("");
  } catch (error) {
    console.error("Failed to load findings", error);
    table.innerHTML = "<tr><td colspan='5'>Failed to load findings.</td></tr>";
  }
}

async function runAnalyzeIncident() {
  const resultEl = document.getElementById("analysisResult");
  const serviceEl = document.getElementById("incidentService");
  const messageEl = document.getElementById("incidentMessage");
  const button = document.getElementById("analyzeIncident");

  const service = serviceEl?.value || "Unknown Service";
  const message = messageEl?.value || "No incident details provided";

  if (button) {
    button.disabled = true;
    button.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Analyzing...';
  }

  try {
    const createResponse = await fetch(`${API_URL}/incidents`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        service_name: service,
        severity: "High",
        root_cause: message,
        status: "OPEN"
      })
    });

    if (!createResponse.ok) {
      throw new Error(`Incident creation failed: ${createResponse.status}`);
    }

    const created = await createResponse.json();
    const incident = created?.data ?? created;
    const incidentId = incident?.incident?.id ?? incident?.id;

    if (!incidentId) {
      throw new Error("No incident ID returned by the backend");
    }

    const analyzeResponse = await fetch(`${API_URL}/incidents/${incidentId}/analyze`, {
      method: "POST"
    });

    if (!analyzeResponse.ok) {
      throw new Error(`Analysis failed: ${analyzeResponse.status}`);
    }

    const result = await analyzeResponse.json();
    const data = getPayloadData(result);

    if (resultEl) {
      resultEl.hidden = false;
      resultEl.innerHTML = `
        <strong>Analysis complete.</strong>
        <p>Root cause: ${data.root_cause ?? "Not available"}</p>
        <p>Confidence: ${data.confidence_score ?? data.confidence ?? data.anomaly_detected ?? "Not available"}</p>
      `;
    }

    await loadFindings();
  } catch (error) {
    console.error(" Analyze Incident failed", error);

    if (resultEl) {
      resultEl.hidden = false;
      resultEl.innerHTML = "<p>Unable to analyze the incident. Check the backend.</p>";
    }
  } finally {
    if (button) {
      button.disabled = false;
      button.innerHTML = '<i class="fa-solid fa-brain"></i> Analyze Incident';
    }
  }
}

window.runAnalyzeIncident = runAnalyzeIncident;
window.loadRCA = loadRCA;
window.loadFindings = loadFindings;

function initRCAPage() {
  loadRCA();
  loadFindings();

  const button = document.getElementById("analyzeIncident");
  if (button) {
    button.removeEventListener("click", runAnalyzeIncident);
    button.addEventListener("click", runAnalyzeIncident);
    button.onclick = runAnalyzeIncident;
  }
}

document.addEventListener("DOMContentLoaded", initRCAPage);
