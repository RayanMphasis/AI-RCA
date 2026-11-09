window.API_URL = window.API_URL || "http://127.0.0.1:8000";

function unwrapLogs(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.data)) return payload.data;
  if (payload && payload.data && Array.isArray(payload.data.logs)) return payload.data.logs;
  if (payload && Array.isArray(payload.logs)) return payload.logs;
  return [];
}

async function loadLogs() {
  const table = document.getElementById("allLogsBody");
  const countNode = document.getElementById("logsCount");

  if (!table) return;

  try {
    const response = await fetch(`${window.API_URL}/logs`);
    if (!response.ok) {
      throw new Error(`Logs request failed: ${response.status}`);
    }

    const payload = await response.json();
    const logs = unwrapLogs(payload);

    table.innerHTML = "";

    if (!logs.length) {
      table.innerHTML = '<tr><td colspan="4">No logs found</td></tr>';
      if (countNode) countNode.innerText = "0 logs found";
      return;
    }

    logs.forEach((log) => {
      table.innerHTML += `
        <tr>
          <td>${log.time ?? log.created_at ?? "-"}</td>
          <td>${log.level ?? log.severity ?? log.log_level ?? "-"}</td>
          <td>${log.service ?? log.service_name ?? log.log_source ?? "-"}</td>
          <td>${log.message ?? log.log_message ?? "-"}</td>
        </tr>
      `;
    });

    if (countNode) {
      countNode.innerText = `${logs.length} logs loaded`;
    }
  } catch (error) {
    console.error("Logs failed to load", error);
    table.innerHTML = '<tr><td colspan="4">Failed to load logs</td></tr>';
    if (countNode) countNode.innerText = "Unable to load logs";
  }
}

window.addEventListener("load", loadLogs);