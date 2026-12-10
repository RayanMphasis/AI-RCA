import ast
import re

with open("load_logs.py", encoding="utf-8") as f:
    tree = ast.parse(f.read())

wanted = {"extract_service_name", "clean_log_message"}

functions = [
    node for node in tree.body
    if isinstance(node, ast.FunctionDef)
    and node.name in wanted
]

namespace = {
    "re": re,
    "KNOWN_SERVICES": [
        "Notification Service",
        "Database Layer",
        "Payment Service",
        "API Gateway",
        "Login Service",
        "Kafka Consumer"
    ]
}

exec(compile(ast.Module(body=functions, type_ignores=[]),
             "load_logs.py", "exec"), namespace)

backend_log = {
    "service_name": "AI-RCA",
    "log": {
        "file": {
            "path": "C:/AI-RCA/backend/application.log"
        }
    }
}

print("Service test:",
      namespace["extract_service_name"](backend_log, "Model generation failed"))

error = (
    "OSError: Can't load the configuration of "
    "'Qwen/Qwen2.5-1.5B-Instruct'"
)

print("Message test:",
      namespace["clean_log_message"](backend_log, error))