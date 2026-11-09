const API_URL = "http://127.0.0.1:8001";



async function loadAlerts() {

    const response =
        await fetch(`${API_URL}/alerts`);

    const alerts =
        await response.json();

    const container =
        document.getElementById(
            "alertsContainer"
        );

    container.innerHTML = "";

    alerts.forEach(alert => {

        container.innerHTML += `
        <div class="alert-card">

            <h4>${alert.alert}</h4>

            <p>${alert.time}</p>

            <p>${alert.status}</p>

        </div>
        `;
    });

    
}

window.onload = loadAlerts;
