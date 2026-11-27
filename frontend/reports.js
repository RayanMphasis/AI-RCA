window.API_URL = window.API_URL || "http://127.0.0.1:8000";

/* -----------------------------
   Load Existing Reports
------------------------------*/
async function loadReports() {

    const tbody =
        document.getElementById("reportsBody");

    const count =
        document.getElementById("reportCount");

    try {

        const response =
            await fetch(
                `${window.API_URL}/reports`
            );

        const result =
            await response.json();

        const reports =
            result?.data?.reports || [];

        tbody.innerHTML = "";

        reports.forEach(report => {

            tbody.innerHTML += `
                <tr>
    <td>${report.id}</td>
    <td>${report.log_id ?? "-"}</td>
    
    <td>${report.severity ?? "-"}</td>
    <td>${report.root_cause ?? "-"}</td>
    <td>${report.recommendation ?? "-"}</td>
    <td>${
        report.confidence_score
            ? Math.round(report.confidence_score * 100)
            : "-"
    }%</td>
    <td>${report.generated_at ?? "-"}</td>
</tr>
            `;

        });

        count.innerText =
            `${reports.length} reports loaded`;

    }
    catch (error) {

        console.error("Failed to load reports", error);

        tbody.innerHTML = `
            <tr>
                <td colspan="8">
                    Failed to load reports
                </td>
            </tr>
        `;
    }
}

/* -----------------------------
   Generate Report By Log ID
------------------------------*/
async function generateReport() {

    const logId =
        document.getElementById("logIdInput")?.value;

    if (!logId) {

        alert(
            "Please enter a Log ID"
        );

        return;
    }

    try {

        const response =
            await fetch(
                `${window.API_URL}/reports/generate/${logId}`,
                {
                    method: "POST"
                }
            );

        const result =
            await response.json();

        if (!response.ok) {

            throw new Error(
                result.detail ||
                "Report generation failed"
            );
        }

        alert(
            "Report generated successfully"
        );

        loadReports();

    }
    catch (error) {

        console.error(error);

        alert(
            error.message ||
            "Failed to generate report"
        );
    }
}

/* -----------------------------
   Event Handlers
------------------------------*/

document
.getElementById("refreshReports")
?.addEventListener(
    "click",
    loadReports
);

document
.getElementById("generateReportBtn")
?.addEventListener(
    "click",
    generateReport
);

/* -----------------------------
   Initial Load
------------------------------*/

window.addEventListener(
    "load",
    loadReports
);