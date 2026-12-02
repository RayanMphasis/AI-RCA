
globalThis.window = globalThis.window || {};
window.API_URL = window.API_URL || "http://127.0.0.1:8000";

const MAX_LOG_ROWS = 10000;
let allLogs = [];

function unwrapLogs(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.data)) return payload.data;
  if (payload && payload.data && Array.isArray(payload.data.logs)) return payload.data.logs;
  if (payload && Array.isArray(payload.logs)) return payload.logs;
  return [];
}

function parseLogDate(rawValue) {
  if (!rawValue && rawValue !== 0) return null;

  const value = rawValue instanceof Date ? rawValue : new Date(rawValue);

  return Number.isNaN(value.getTime()) ? null : value;
}

function getTimeRangeStart(selectedRange, now = new Date()) {
  const baseDate = new Date(now);

  switch (selectedRange) {
    case "recent":
      baseDate.setHours(now.getHours() - 1);
      return baseDate;
    case "today":
      return new Date(now.getFullYear(), now.getMonth(), now.getDate());
    case "7days":
      baseDate.setDate(now.getDate() - 7);
      return baseDate;
    case "30days":
      baseDate.setDate(now.getDate() - 30);
      return baseDate;
    case "3months":
      baseDate.setMonth(now.getMonth() - 3);
      return baseDate;
    case "6months":
      baseDate.setMonth(now.getMonth() - 6);
      return baseDate;
    case "1year":
      baseDate.setFullYear(now.getFullYear() - 1);
      return baseDate;
    case "all":
    default:
      return null;
  }
}

function matchesTimeRange(log, selectedRange, now = new Date()) {
  if (!selectedRange || selectedRange === "all") return true;

  const startDate = getTimeRangeStart(selectedRange, now);
  if (!startDate) return true;

  const logDate = parseLogDate(
    log.timestamp ?? log.time ?? log.created_at ??
    log.date ?? log.ts ?? log["@timestamp"]
  );

  if (!logDate) return true;

  return logDate >= startDate && logDate <= now;
}

// Clean timestamps and redundant metadata from displayed messages
function cleanLogMessage(rawMessage) {
  let message = String(rawMessage || "-");

  // Remove timestamp at the beginning
  message = message.replace(
    /^\s*\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z)?\s*[-|]?\s*/,
    ""
  );

  // Remove common severity prefixes
  message = message.replace(
    /^\s*(INFO|ERROR|WARNING|WARN|CRITICAL|DEBUG)\s*[-:|]\s*/i,
    ""
  );

  // Remove trailing system metadata
  message = message.split(/System logs:/i)[0];

  return message.trim() || "-";
}

function renderLogs(logs) {
  const table = document.getElementById("allLogsBody");
  const countNode = document.getElementById("logsCount");

  if (!table) return;

  const visibleLogs = logs.slice(0, MAX_LOG_ROWS);
  const fragment = document.createDocumentFragment();

  if (!logs.length) {
    table.replaceChildren();
    table.innerHTML = '<tr><td colspan="5">No logs found</td></tr>';
    if (countNode) countNode.innerText = "0 logs found";
    return;
  }

  visibleLogs.forEach((log) => {
    const row = document.createElement("tr");

    const timestamp = log.timestamp ?? log.time ?? log.created_at ?? log.date ?? "-";
    const level = log.level ?? log.severity ?? log.log_level ?? "-";
    const service = log.service ?? log.service_name ?? log.log_source ?? "-";

    const message = cleanLogMessage(
      log.message ?? log.log_message ?? "-"
    );

    const logId = log.id ?? log.log_id ?? log.logId ?? "-";

    [logId, timestamp, level, service, message].forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = String(value ?? "-");
      row.appendChild(cell);
    });

    fragment.appendChild(row);
  });

  table.replaceChildren(fragment);

  if (countNode) {
    if (logs.length > visibleLogs.length) {
      countNode.innerText = `Showing ${visibleLogs.length} of ${logs.length} logs`;
    } else {
      countNode.innerText = `${logs.length} logs loaded`;
    }
  }
}

function applyFilters() {
  const searchInput = document.getElementById("logSearch");
  const levelInput = document.getElementById("levelFilter");
  const serviceInput = document.getElementById("serviceFilter");
  const timeInput = document.getElementById("timeFilter");

  const searchTerm = (searchInput ? searchInput.value : "").trim().toLowerCase();
  const levelFilter = (levelInput ? levelInput.value : "").trim().toUpperCase();
  const serviceFilter = (serviceInput ? serviceInput.value : "").trim().toLowerCase();
  const selectedRange = timeInput ? timeInput.value : "all";

  const filtered = allLogs.filter((log) => {
    const logLevel = String(
      log.level ?? log.severity ?? log.log_level ?? ""
    ).trim().toUpperCase();

    const logService = String(
      log.service ?? log.service_name ?? log.log_source ?? ""
    ).toLowerCase();

    const rawMessage = String(
      log.message ?? log.log_message ?? ""
    );

    const searchableText = (
      `${logLevel} ${logService} ${rawMessage} ` +
      `${log.timestamp ?? log.time ?? ""}`
    ).toLowerCase();

    const matchesSearch =
      !searchTerm || searchableText.includes(searchTerm);

    const matchesLevel =
      !levelFilter ||
      logLevel === levelFilter ||
      (levelFilter === "WARNING" && logLevel === "WARN");

    const matchesService =
      !serviceFilter || logService === serviceFilter;

    const matchesTime =
      matchesTimeRange(log, selectedRange);

    return matchesSearch && matchesLevel && matchesService && matchesTime;
  });

  renderLogs(filtered);
}

function attachFilterHandlers() {
  const controls = [
    { id: "logSearch", event: "input" },
    { id: "levelFilter", event: "change" },
    { id: "serviceFilter", event: "change" },
    { id: "timeFilter", event: "change" }
  ];

  controls.forEach(({ id, event }) => {
    const element = document.getElementById(id);
    if (!element) return;

    element.addEventListener(event, applyFilters);
  });
}

async function loadLogs() {
  const table = document.getElementById("allLogsBody");
  const countNode = document.getElementById("logsCount");

  if (!table) return;

  try {
    const response = await fetch(
      `${window.API_URL}/logs?limit=${MAX_LOG_ROWS}`
    );

    if (!response.ok) {
      throw new Error(`Logs request failed: ${response.status}`);
    }

    const payload = await response.json();
    const logs = unwrapLogs(payload);

    allLogs = logs;
    applyFilters();

    if (!logs.length && countNode) {
      countNode.innerText = "0 logs found";
    }
  } catch (error) {
    console.error("Logs failed to load", error);

    table.innerHTML =
      '<tr><td colspan="5">Failed to load logs</td></tr>';

    if (countNode) {
      countNode.innerText = "Unable to load logs";
    }
  }
}

function initializeLogsPage() {
  attachFilterHandlers();
  loadLogs();
}

if (typeof window !== "undefined") {
  window.getTimeRangeStart = getTimeRangeStart;

  if (typeof window.addEventListener === "function") {
    window.addEventListener("load", initializeLogsPage);
  } else {
    window.onload = initializeLogsPage;
  }
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    unwrapLogs,
    parseLogDate,
    getTimeRangeStart,
    matchesTimeRange,
    cleanLogMessage,
    applyFilters
  };
}
