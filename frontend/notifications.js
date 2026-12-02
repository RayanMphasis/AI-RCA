
const ALERTS_API_URL = "http://127.0.0.1:8000/alerts/database";

const STORAGE_KEY = "aiRcaNotifications";
const SEEN_KEY = "aiRcaSeenAlertIds";

let notificationInitialized = false;
let knownAlertIds = new Set();
let newNotifications = JSON.parse(
    localStorage.getItem(STORAGE_KEY) || "[]"
);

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

    bell.addEventListener("click", function (event) {
        event.stopPropagation();

        const opening = dropdown.style.display === "none";

        dropdown.style.display = opening ? "block" : "none";
        bell.setAttribute("aria-expanded", String(opening));
    });

    document.addEventListener("click", function (event) {
        if (!wrapper.contains(event.target)) {
            dropdown.style.display = "none";
            bell.setAttribute("aria-expanded", "false");
        }
    });

    renderNotifications();
}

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

function isErrorAlert(alert) {
    const severity = String(alert.severity || "").toUpperCase();

    return ["ERROR", "CRITICAL", "HIGH"].includes(severity);
}

function saveNotifications() {
    localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(newNotifications)
    );
}

async function updateNotifications() {
    try {
        const response = await fetch(ALERTS_API_URL);

        if (!response.ok) {
            throw new Error("Unable to fetch alerts");
        }

        const result = await response.json();

        const alerts = Array.isArray(result)
            ? result
            : result.data || result.alerts || [];

        const errorAlerts = alerts.filter(isErrorAlert);

        // First load: mark all existing alerts as already seen.
        if (!notificationInitialized) {
            errorAlerts.forEach(alert => {
                const id = getAlertId(alert);
                if (id) knownAlertIds.add(id);
            });

            notificationInitialized = true;
            renderNotifications();
            return;
        }

        let changed = false;

        // Later checks: add only newly detected error alerts.
        errorAlerts.forEach(alert => {
            const id = getAlertId(alert);

            if (!id || knownAlertIds.has(id)) return;

            knownAlertIds.add(id);

            newNotifications.unshift({
                id,
                severity: alert.severity || "ERROR",
                message: alert.message ||
                         alert.log_message ||
                         alert.description ||
                         "New error detected",
                time: alert.created_at ||
                      alert.timestamp ||
                      ""
            });

            changed = true;
        });

        if (changed) {
            saveNotifications();
            renderNotifications();
        }

    } catch (error) {
        console.error("Notification update failed:", error);
    }
}

function renderNotifications() {
    const count = document.getElementById("notificationCount");
    const dropdown = document.getElementById("notificationDropdown");

    if (count) {
        count.textContent = newNotifications.length > 99
            ? "99+"
            : newNotifications.length;

        count.style.display = newNotifications.length ? "flex" : "none";
    }

    if (!dropdown) return;

    dropdown.innerHTML = `
        <div style="display:flex;justify-content:space-between;
                    align-items:center;margin-bottom:12px;">
            <strong>New Notifications</strong>
            <span>${newNotifications.length} new</span>
        </div>

        <div id="notificationList"></div>
    `;

    const list = dropdown.querySelector("#notificationList");

    if (!newNotifications.length) {
        list.innerHTML = `
            <p style="text-align:center;color:#777;padding:20px;">
                No new error notifications
            </p>
        `;
        return;
    }

    list.innerHTML = newNotifications.map(item => `
        <div style="padding:12px 5px;border-bottom:1px solid #eee;">
            <strong style="color:#dc2626;">
                ${escapeText(item.severity)}
            </strong>

            <p style="margin:6px 0;font-size:13px;">
                ${escapeText(item.message)}
            </p>

            <small style="color:#777;">
                ${escapeText(item.time)}
            </small>
        </div>
    `).join("");
}

document.addEventListener("DOMContentLoaded", () => {
    setupNotificationBell();
    updateNotifications();

    setInterval(updateNotifications, 10000);
});
