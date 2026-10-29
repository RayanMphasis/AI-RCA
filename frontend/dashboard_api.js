console.log("dashboard-api loaded");

async function loadDashboard() {
    try {

        const response = await fetch(
            "http://127.0.0.1:8000/dashboard"
        );

        const data = await response.json();

        console.log("API Data:", data);

        document.getElementById("totalLogs").innerText =
            data.total_logs;

        document.getElementById("totalErrors").innerText =
            data.total_errors;

        document.getElementById("totalWarnings").innerText =
            data.total_warnings;

        document.getElementById("totalFindings").innerText =
            data.rca_findings;

        document.getElementById("lastUpdated").innerText =
            "Dashboard Updated Successfully";

    } catch (error) {

        console.error(error);

        document.getElementById("lastUpdated").innerText =
            "Failed to load dashboard data";
    }
}

window.onload = loadDashboard;

async function loadLogs() {

    const response =
        await fetch(
            "http://127.0.0.1:8000/logs"
        );

    const logs =
        await response.json();

    const table =
        document.getElementById(
            "logsTableBody"
        );

    table.innerHTML = "";

    logs.forEach(log => {

        table.innerHTML += `
        <tr>
            <td>${log.id}</td>
            <td>${log.service}</td>
            <td>${log.level}</td>
            <td>${log.message}</td>
        </tr>
        `;
    });
}

loadLogs();

async function loadRCA() {

    const response =
        await fetch(
            "http://127.0.0.1:8000/analysis"
        );

    const findings =
        await response.json();

    const list =
        document.getElementById(
            "rcaList"
        );

    list.innerHTML = "";

    findings.forEach(item => {

        list.innerHTML += `
        <li>
          ${item.error}
          ➜
          ${item.root_cause}
        </li>
        `;
    });
}

loadRCA();