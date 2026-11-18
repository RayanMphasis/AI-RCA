import random
import time
from datetime import datetime

import pymysql

connection = pymysql.connect(
    host="localhost",
    user="root",
    password="root@39",
    database="ai_rca_v2"
)

cursor = connection.cursor()

services = {
    "Payment Service": {
        "INFO": [
            "Payment completed successfully",
            "Payment request validated",
            "Transaction initiated"
        ],
        "WARNING": [
            "Payment processing delay detected",
            "External payment latency high"
        ],
        "ERROR": [
            "Payment gateway timeout",
            "Payment transaction failed"
        ]
    },

    "User Service": {
        "INFO": [
            "User login successful",
            "JWT token generated"
        ],
        "WARNING": [
            "Multiple login failures detected"
        ],
        "ERROR": [
            "User profile fetch failed"
        ]
    },

    "Order Service": {
        "INFO": [
            "Order created successfully",
            "Order shipped successfully"
        ],
        "WARNING": [
            "Order processing delayed"
        ],
        "ERROR": [
            "Order placement failed"
        ]
    },

    "Inventory Service": {
        "INFO": [
            "Inventory updated"
        ],
        "WARNING": [
            "Low inventory detected"
        ],
        "ERROR": [
            "Inventory synchronization failed"
        ]
    },

    "Notification Service": {
        "INFO": [
            "Email notification sent",
            "SMS delivered"
        ],
        "WARNING": [
            "Notification delivery delayed"
        ],
        "ERROR": [
            "Notification queue overflow"
        ]
    },

    "API Gateway": {
        "INFO": [
            "Request routed successfully"
        ],
        "WARNING": [
            "High API response time"
        ],
        "ERROR": [
            "Gateway timeout"
        ]
    }
}

print("Demo Log Generator Started...")

while True:

    service = random.choice(
        list(services.keys())
    )

    severity = random.choices(
        ["INFO", "WARNING", "ERROR"],
        weights=[70, 20, 10]
    )[0]

    message = random.choice(
        services[service][severity]
    )

    if severity == "INFO":

        status_code = 200
        latency = random.randint(50, 300)
        cpu = random.randint(20, 60)
        memory = random.randint(20, 60)

    elif severity == "WARNING":

        status_code = 429
        latency = random.randint(1000, 3000)
        cpu = random.randint(70, 85)
        memory = random.randint(70, 85)

    else:

        status_code = 500
        latency = random.randint(3000, 6000)
        cpu = random.randint(85, 100)
        memory = random.randint(85, 100)

    cursor.execute(
        """
        INSERT INTO logs
        (
            timestamp,
            service_name,
            severity,
            status_code,
            latency_ms,
            cpu_usage,
            memory_usage,
            message
        )
        VALUES
        (
            NOW(),
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s
        )
        """,
        (
            service,
            severity,
            status_code,
            latency,
            cpu,
            memory,
            message
        )
    )

    connection.commit()

    print(
        f"[{severity}] {service} : {message}"
    )

    time.sleep(2)