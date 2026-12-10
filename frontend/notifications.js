
const ALERTS_API_URL = "http://127.0.0.1:8000/alerts/database";

const KNOWN_ALERTS_KEY = "aiRcaKnownAlertIds_v2";
const NEW_NOTIFICATIONS_KEY = "aiRcaFreshNotifications_v2";

let notificationInitialized = false;
let notificationUpdateInProgress = false;

let knownAlertIds = new Set(
    JSON.parse(localStorage.getItem(KNOWN_ALERTS_KEY) || "[]")
);

let newNotifications = JSON.parse(
    localStorage.getItem(NEW_NOTIFICATIONS_KEY) || "[]"
);


// --------------------------------------------------
// NORMALIZE API RESPONSE
// --------------------------------------------------

function normalizeNotificationResponse(result) {
    if (Array.isArray(result)) return result;

    if (Array.isArray(result?.data)) return result.data;

    if (Array.isArray(result?.data?.alerts)) {
        return result.data.alerts;
    }

    if (Array.isArray(result?.alerts)) return result.alerts;

    return [];
}


// --------------------------------------------------
// NOTIFICATION HELPERS
// --------------------------------------------------

function escapeText(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}

function getAlertId(alert) {
    return String(alert.id ?? alert.alert_id ?? "");
}

function isNewAlert(alert) {
    return String(alert.status || "NEW").toUpperCase() === "NEW";
}

function isErrorAlert(alert) {
    const severity = String(alert.severity || "").toUpperCase();

    return ["ERROR", "CRITICAL", "HIGH"].includes(severity);
}

function saveNotificationState() {
    localStorage.setItem(
        KNOWN_ALERTS_KEY,
        JSON.stringify([...knownAlertIds])
    );

    localStorage.setItem(
        NEW_NOTIFICATIONS_KEY,
        JSON.stringify(newNotifications)
    );
}


// --------------------------------------------------
// NOTIFICATION BELL
// --------------------------------------------------

function setupNotificationBell() {
    const bell = document.getElementById("notificationBell");

    if (!bell) return;

    const wrapper = bell.parentElement;
    wrapper.style.position = "relative";

    let dropdown = document.getElementById("notificationDropdown");

    if (!dropdown) {
        dropdown = document.createElement("div");
        dropdown.id = "notificationDropdown";

        Object.assign(dropdown.style, {
            display: "none",
            position: "absolute",
            top: "48px",
            right: "0",
            width: "350px",
            maxWidth: "calc(100vw - 30px)",
            maxHeight: "400px",
            overflowY: "auto",
            background: "#fff",
            border: "1px solid #e5e7eb",
            borderRadius: "12px",
            boxShadow: "0 8px 25px rgba(0,0,0,0.15)",
            zIndex: "99999",
            color: "#1f2937",
            padding: "14px"
        });

        wrapper.appendChild(dropdown);
    }

    if (bell.dataset.notificationInitialized === "true") {
        renderNotifications();
        return;
    }

    bell.dataset.notificationInitialized = "true";

    bell.addEventListener("click", event => {
        event.stopPropagation();

        const opening = dropdown.style.display === "none";

        dropdown.style.display = opening ? "block" : "none";

        bell.setAttribute("aria-expanded", String(opening));
    });

    document.addEventListener("click", event => {
        if (!wrapper.contains(event.target)) {
            dropdown.style.display = "none";
            bell.setAttribute("aria-expanded", "false");
        }
    });

    renderNotifications();
}


// --------------------------------------------------
// UPDATE BELL COUNT
// --------------------------------------------------

function updateNotificationBadge() {
    const badge = document.getElementById("notificationCount");

    if (!badge) return;

    const count = newNotifications.length;

    badge.textContent = count > 99 ? "99+" : String(count);
    badge.dataset.count = String(count);

    badge.style.display = count > 0 ? "flex" : "none";
}


// --------------------------------------------------
// FETCH ONLY NEWLY ARRIVED ALERTS
// --------------------------------------------------

async function updateNotifications() {
    if (notificationUpdateInProgress) return;

    notificationUpdateInProgress = true;

    try {
        const response = await fetch(ALERTS_API_URL, {
            method: "GET",
            headers: {
                Accept: "application/json"
            },
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error(
                `Unable to fetch alerts: HTTP ${response.status}`
            );
        }

        const result = await response.json();
        const alerts = normalizeNotificationResponse(result);

        // FIRST LOAD:
        // Remember all existing alerts but do not display them.
        if (!notificationInitialized) {
            alerts.forEach(alert => {
                const id = getAlertId(alert);

                if (id) knownAlertIds.add(id);
            });

            notificationInitialized = true;

            saveNotificationState();
            renderNotifications();

            console.log(
                "Existing alerts ignored. Waiting for new alerts."
            );

            return;
        }

        let changed = false;

        // LATER LOADS:
        // Display only alerts that have appeared after initialization.
        alerts.forEach(alert => {
            const id = getAlertId(alert);

            if (!id || knownAlertIds.has(id)) return;

            // Remember the alert immediately to prevent duplicates.
            knownAlertIds.add(id);
            changed = true;

            if (!isNewAlert(alert) || !isErrorAlert(alert)) {
                return;
            }

            newNotifications.unshift({
                id,
                severity: alert.severity || "ERROR",
                message:
                    alert.message ||
                    alert.description ||
                    "New error detected",
                service: alert.service_name || "Application",
                time: alert.created_at || alert.timestamp || ""
            });
        });

        if (changed) {
            saveNotificationState();
            renderNotifications();

            console.log(
                "New notifications detected:",
                newNotifications.length
            );
        }

    } catch (error) {
        console.error("Notification update failed:", error);

    } finally {
        notificationUpdateInProgress = false;
    }
}


// --------------------------------------------------
// RENDER NEW NOTIFICATIONS
// --------------------------------------------------

function renderNotifications() {
    const dropdown = document.getElementById("notificationDropdown");

    updateNotificationBadge();

    if (!dropdown) return;

    const count = newNotifications.length;

    dropdown.innerHTML = `
        <div style="
            display:flex;
            justify-content:space-between;
            align-items:center;
            margin-bottom:12px;
        ">
            <strong>New Notifications</strong>

            <span style="font-size:13px;color:#64748b;">
                ${count} new
            </span>
        </div>

        <div id="notificationList"></div>
    `;

    const list = dropdown.querySelector("#notificationList");

    if (!count) {
        list.innerHTML = `
            <p style="
                text-align:center;
                color:#777;
                padding:20px;
            ">
                No new notifications. Waiting for new alerts.
            </p>
        `;

        return;
    }

    list.innerHTML = newNotifications.slice(0, 50).map(item => `
        <div style="
            padding:12px 5px;
            border-bottom:1px solid #eee;
        ">
            <strong style="color:#dc2626;">
                ${escapeText(item.severity)}
            </strong>

            <p style="
                margin:6px 0;
                font-size:13px;
                color:#334155;
            ">
                ${escapeText(item.message)}
            </p>

            <small style="color:#64748b;">
                ${escapeText(item.service)}
            </small>

            <br>

            <small style="color:#777;">
                ${escapeText(item.time)}
            </small>
        </div>
    `).join("");
}


// --------------------------------------------------
// INITIALIZE
// --------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
    setupNotificationBell();

    updateNotifications();

    // Check for newly generated alerts every 10 seconds.
    setInterval(updateNotifications, 10000);
});
