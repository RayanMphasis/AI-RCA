const API_URL = "http://127.0.0.1:8000";

async function loadReports() {

    const response =
        await fetch(`${API_URL}/reports`);

    const reports =
        await response.json();

    const container =
        document.getElementById(
            "reportContainer"
        );

    container.innerHTML = "";

    reports.forEach(report => {

        container.innerHTML += `
        <div class="report-card">

            <h3>${report.name}</h3>

            <p>${report.date}</p>

            <button>
                Download
            </button>

        </div>
        `;
    });
}

window.onload = loadReports;