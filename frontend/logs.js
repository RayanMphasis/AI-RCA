
"use strict";

window.API_URL = window.API_URL || "http://127.0.0.1:8000";

const MAX_LOG_ROWS = 30000;

let allLogs = [];
let logsPageInitialized = false;
let logsRequestInProgress = false;

// --------------------------------------------------
// RESPONSE HANDLING
// --------------------------------------------------

function unwrapLogs(payload) {
    if (Array.isArray(payload)) return payload;

    if (payload && Array.isArray(payload.data)) {
        return payload.data;
    }

    if (payload && payload.data &&
        Array.isArray(payload.data.logs)) {
        return payload.data.logs;
    }

    if (payload && Array.isArray(payload.logs)) {
        return payload.logs;
    }

    return [];
}

// --------------------------------------------------
// DATE HANDLING
// --------------------------------------------------

function parseLogDate(rawValue) {
    if (rawValue === null || rawValue === undefined || rawValue === "") {
        return null;
    }

    const value = rawValue instanceof Date
        ? rawValue
        : new Date(rawValue);

    return Number.isNaN(value.getTime()) ? null : value;
}

function getTimeRangeStart(selectedRange, now = new Date()) {
    const baseDate = new Date(now);

    switch (selectedRange) {
        case "recent":
            baseDate.setHours(baseDate.getHours() - 1);
            return baseDate;

        case "today":
            return new Date(
                now.getFullYear(),
                now.getMonth(),
                now.getDate()
            );

        case "7days":
            baseDate.setDate(baseDate.getDate() - 7);
            return baseDate;

        case "30days":
            baseDate.setDate(baseDate.getDate() - 30);
            return baseDate;

        case "3months":
            baseDate.setMonth(baseDate.getMonth() - 3);
            return baseDate;

        case "6months":
            baseDate.setMonth(baseDate.getMonth() - 6);
            return baseDate;

        case "1year":
            baseDate.setFullYear(baseDate.getFullYear() - 1);
            return baseDate;

        case "all":
        default:
            return null;
    }
}

function matchesTimeRange(log, selectedRange, now = new Date()) {
    if (!selectedRange || selectedRange === "all") {
        return true;
    }

    const startDate = getTimeRangeStart(selectedRange, now);

    if (!startDate) return true;

    const logDate = parseLogDate(
        log.timestamp ??
        log.time ??
        log.created_at ??
        log.date ??
        log.ts ??
        log["@timestamp"]
    );

    if (!logDate) return false;

    return logDate >= startDate && logDate <= now;
}

// --------------------------------------------------
// MESSAGE CLEANING
// --------------------------------------------------

function cleanLogMessage(rawMessage) {
    let message = String(rawMessage || "-");

    message = message.replace(
        /^\s*\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z)?\s*[-|]?\s*/,
        ""
    );

    message = message.replace(
        /^\s*(INFO|ERROR|WARNING|WARN|CRITICAL|DEBUG)\s*[-:|]\s*/i,
        ""
    );

    message = message.split(/System logs:/i)[0];

    return message.trim() || "-";
}

// --------------------------------------------------
// TABLE RENDERING
// --------------------------------------------------

function renderLogs(logs) {
    const table = document.getElementById("allLogsBody");
    const countNode = document.getElementById("logsCount");

    if (!table) return;

    const visibleLogs = logs.slice(0, MAX_LOG_ROWS);
    const fragment = document.createDocumentFragment();

    if (!logs.length) {
        table.innerHTML =
            '<tr><td colspan="5">No logs found</td></tr>';

        if (countNode) {
            countNode.innerText = "0 logs found";
        }

        return;
    }

    visibleLogs.forEach((log) => {
        const row = document.createElement("tr");

        const timestamp =
            log.timestamp ??
            log.time ??
            log.created_at ??
            log.date ??
            "-";

        const level =
            log.level ??
            log.severity ??
            log.log_level ??
            "-";

        const service =
            log.service ??
            log.service_name ??
            log.log_source ??
            "-";

        const message = cleanLogMessage(
            log.message ??
            log.log_message ??
            "-"
        );

        const logId =
            log.id ??
            log.log_id ??
            log.logId ??
            "-";

        [
            logId,
            timestamp,
            level,
            service,
            message
        ].forEach((value) => {
            const cell = document.createElement("td");

            cell.textContent = String(value ?? "-");

            row.appendChild(cell);
        });

        fragment.appendChild(row);
    });

    table.replaceChildren(fragment);

    if (countNode) {
        countNode.innerText =
            logs.length > visibleLogs.length
                ? `Showing ${visibleLogs.length} of ${logs.length} logs`
                : `${logs.length} logs loaded`;
    }
}

// --------------------------------------------------
// FILTERING
// --------------------------------------------------

function applyFilters() {
    const searchInput = document.getElementById("logSearch");
    const levelInput = document.getElementById("levelFilter");
    const serviceInput = document.getElementById("serviceFilter");
    const timeInput = document.getElementById("timeFilter");

    const searchTerm = (
        searchInput ? searchInput.value : ""
    ).trim().toLowerCase();

    const levelFilter = (
        levelInput ? levelInput.value : ""
    ).trim().toUpperCase();

    const serviceFilter = (
        serviceInput ? serviceInput.value : ""
    ).trim().toLowerCase();

    const selectedRange = timeInput
        ? timeInput.value
        : "all";

    const filtered = allLogs.filter((log) => {
        const logLevel = String(
            log.level ??
            log.severity ??
            log.log_level ??
            ""
        ).trim().toUpperCase();

        const logService = String(
            log.service ??
            log.service_name ??
            log.log_source ??
            ""
        ).trim().toLowerCase();

        const rawMessage = String(
            log.message ??
            log.log_message ??
            ""
        );

        const timestamp = String(
            log.timestamp ??
            log.time ??
            log.created_at ??
            ""
        );

        const searchableText = (
            `${logLevel} ${logService} ${rawMessage} ${timestamp}`
        ).toLowerCase();

        const matchesSearch =
            !searchTerm ||
            searchableText.includes(searchTerm);

        const matchesLevel =
            !levelFilter ||
            logLevel === levelFilter ||
            (levelFilter === "WARNING" && logLevel === "WARN");

        const matchesService =
            !serviceFilter ||
            logService === serviceFilter;

        const matchesTime =
            matchesTimeRange(log, selectedRange);

        return (
            matchesSearch &&
            matchesLevel &&
            matchesService &&
            matchesTime
        );
    });

    renderLogs(filtered);
}

// --------------------------------------------------
// FILTER EVENT HANDLERS
// --------------------------------------------------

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

// --------------------------------------------------
// LOAD LOGS FROM BACKEND
// --------------------------------------------------

async function loadLogs() {
    const table = document.getElementById("allLogsBody");
    const countNode = document.getElementById("logsCount");
    const refreshButton = document.getElementById("refreshLogs");

    if (!table || logsRequestInProgress) {
        return;
    }

    logsRequestInProgress = true;

    if (refreshButton) {
        refreshButton.disabled = true;
    }

    try {
        const response = await fetch(
            `${window.API_URL}/logs?limit=${MAX_LOG_ROWS}`,
            {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                }
            }
        );

        if (!response.ok) {
            throw new Error(
                `Logs request failed: HTTP ${response.status}`
            );
        }

        const payload = await response.json();

        allLogs = unwrapLogs(payload);

        applyFilters();

    } catch (error) {
        console.error("Logs failed to load:", error);

        table.innerHTML =
            '<tr><td colspan="5">Failed to load logs. Please try again.</td></tr>';

        if (countNode) {
            countNode.innerText = "Unable to load logs";
        }

    } finally {
        logsRequestInProgress = false;

        if (refreshButton) {
            refreshButton.disabled = false;
        }
    }
}

// --------------------------------------------------
// PAGE INITIALIZATION
// --------------------------------------------------

function initializeLogsPage() {
    if (logsPageInitialized) return;

    logsPageInitialized = true;

    attachFilterHandlers();

    const refreshButton = document.getElementById("refreshLogs");

    if (refreshButton) {
        refreshButton.addEventListener("click", loadLogs);
    }

    loadLogs();
}

// --------------------------------------------------
// SAFE INITIALIZATION
// --------------------------------------------------

if (document.readyState === "loading") {
    document.addEventListener(
        "DOMContentLoaded",
        initializeLogsPage,
        { once: true }
    );
} else {
    initializeLogsPage();
}

// --------------------------------------------------
// EXPORTS
// --------------------------------------------------

window.getTimeRangeStart = getTimeRangeStart;
window.loadLogs = loadLogs;
window.applyLogFilters = applyFilters;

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
