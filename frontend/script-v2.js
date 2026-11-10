window.API_URL = window.API_URL || "http://127.0.0.1:8000";

async function loadRCA() {

    try {

        const response =
            await fetch(`${window.API_URL}/analyze`);

        const result =
            await response.json();

        console.log("RCA Result:", result);

        const rootCause =
            document.getElementById("rootCause");

        const confidence =
            document.getElementById("confidence");

        if (rootCause) {

            rootCause.innerText =
                "Root Cause: " +
                result.data.root_cause;
        }

        if (confidence) {

            confidence.innerText =
                "Anomaly Detected: " +
                result.data.anomaly_detected;
        }

    } catch (error) {

        console.error(
            "RCA backend connection failed",
            error
        );
    }
}

window.addEventListener(
    "load",
    loadRCA
);