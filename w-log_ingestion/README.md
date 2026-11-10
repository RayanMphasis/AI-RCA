# Log ingestion utilities

This folder contains the sample log generator and loader used to feed the AI-RCA project.

## Backend-ready behavior

- The backend now loads sample data from the project ingestion folder when the database is empty.
- The ingestion scripts use project-relative paths, so they work from any working directory.
- The loader pushes data to the backend `/logs` endpoint, which is the same API used by the frontend log dashboard.

## Run the generator

```bash
cd w-log_ingestion
python generate_logs.py --count 50 --delay 2
```

## Load the JSON sample set into the backend

```bash
cd w-log_ingestion
python load_logs.py --backend-url http://127.0.0.1:8000/logs
```

## Notes

- `generate_logs.py` writes text log lines to `sample_logs/application.log`.
- `load_logs.py` reads `parsed_logs.json` and submits each record to the FastAPI backend.
- The backend falls back to the ingestion sample data automatically when the database has no logs yet.
