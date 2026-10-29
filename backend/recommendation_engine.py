def get_recommendations(root_cause):

    recommendations = {

        "Database Issue": [
            "Check database connectivity",
            "Verify database credentials",
            "Restart database service"
        ],

        "Memory Issue": [
            "Check memory usage",
            "Investigate memory leaks",
            "Scale application resources"
        ],

        "Network Issue": [
            "Verify network connectivity",
            "Check service endpoints",
            "Review firewall settings"
        ]
    }

    return recommendations.get(
        root_cause,
        ["No recommendation available"]
    )