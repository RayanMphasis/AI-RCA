const API_URL = "http://127.0.0.1:8000";

async function loadRCA() {

    try {

        const response =
            await fetch(`${API_URL}/analysis`);

        const findings =
            await response.json();

        const container =
            document.getElementById(
                "rcaContainer"
            );

        container.innerHTML = "";

        findings.forEach(item => {

            container.innerHTML += `
            <div class="rca-card">

                <h3>${item.incident}</h3>

                <p>
                Root Cause:
                ${item.root_cause}
                </p>

                <p>
                Confidence:
                ${item.confidence}
                </p>

            </div>
            `;
        });

    } catch(error) {

        console.error(error);
    }
}

window.onload = loadRCA;
