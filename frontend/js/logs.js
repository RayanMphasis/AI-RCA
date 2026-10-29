const API_URL = "http://127.0.0.1:8000";

async function loadLogs() {

    try {

        const response =
            await fetch(`${API_URL}/logs`);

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
                    <td>${log.time}</td>
                    <td>${log.level}</td>
                    <td>${log.service}</td>
                    <td>${log.message}</td>
                </tr>
            `;
        });

    } catch(error) {

        console.error(error);
    }
}

window.onload = loadLogs;
