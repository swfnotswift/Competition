# Dify Support Kit

This directory makes the competition executable with Dify instead of leaving it
as a paper-only contest design.

## What It Provides

- `baseline_service.py`: a FastAPI reference tool server with prediction,
  document QA, data QA, visualization, and mock report endpoints.
- `openapi_tools.yaml`: the OpenAPI file that can be imported into Dify as
  external tools.
- `smoke_test.py`: an end-to-end local test that validates the baseline service,
  OpenAPI operation IDs, and Part 1 evaluator integration.

## Start the Baseline Tool Server

From `Competition/`:

```powershell
python -m uvicorn dify_support.baseline_service:app --host 0.0.0.0 --port 8001
```

When Dify runs in Docker Desktop, import the OpenAPI tool with this server URL:

```text
http://host.docker.internal:8001
```

When Dify runs on the same host without Docker, use:

```text
http://127.0.0.1:8001
```

## Run the Smoke Test

From `Competition/`:

```powershell
python dify_support/smoke_test.py
```

The smoke test writes outputs to `Competition/outputs/smoke_test/`.

## Expected Participant Replacement

Participants can keep the same OpenAPI contract and replace the implementation
behind these endpoints. The evaluator calls the HTTP endpoints; Dify uses the
same endpoints through OpenAPI tools.
