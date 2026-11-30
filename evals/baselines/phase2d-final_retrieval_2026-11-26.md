# Retrieval evaluation

Bank: 107 questions. Configured threshold: 0.6. App fingerprint `8a0970eaa30d`.

Relevance is a heuristic label (topic or skill-tag match, see dataset/retrieval_cases.json).

## Threshold calibration (non-held-out cases)

| Threshold | Precision | Supported cases with >= 3 questions | Unsupported cases with any question |
|---|---|---|---|
| 0.50 | 1.0 | 7/7 | 0 |
| 0.52 | 1.0 | 7/7 | 0 |
| 0.54 | 1.0 | 7/7 | 0 |
| 0.56 | 1.0 | 7/7 | 0 |
| 0.58 | 1.0 | 7/7 | 0 |
| 0.60 | 1.0 | 7/7 | 0 |
| 0.62 | 0.971 | 7/7 | 0 |
| 0.64 | 0.97 | 7/7 | 0 |
| 0.66 | 0.88 | 5/7 | 0 |

## All cases at the configured threshold

| Case | Held out | Supported expected | Retrieved | Relevant | Precision | Questions (similarity) |
|---|---|---|---|---|---|---|
| `backend_python_gaps` | False | True | 5 | 5 | 1.0 | do-containerize (0.7022), do-aws-deploy (0.6734), ai-model-serving (0.6712), be-python-perf (0.6551), be-fastapi-async (0.6521) |
| `frontend_react_optional_gaps` | False | True | 5 | 5 | 1.0 | fe-typescript-types (0.6936), fe-component-library (0.6633), fe-vue-vs-react (0.6577), fe-unit-test-components (0.6446), fe-react-state (0.6443) |
| `senior_platform` | False | True | 5 | 5 | 1.0 | do-k8s-scale (0.6738), do-aws-deploy (0.6413), gen-mentoring (0.6911), do-k8s-deploy (0.6406), do-k8s-debug (0.6323) |
| `qa_automation` | False | True | 5 | 5 | 1.0 | qa-pytest-fixtures (0.6771), qa-flaky-tests (0.6647), qa-automation-strategy (0.6859), qa-test-plan (0.676), qa-mocking (0.6167) |
| `security_engineer` | False | True | 5 | 5 | 1.0 | sec-threat-model (0.7004), sec-owasp (0.6789), sec-pentest (0.6755), sec-secrets (0.6707), sec-vuln-mgmt (0.6683) |
| `ai_engineer_llm` | False | True | 5 | 5 | 1.0 | ai-add-rag (0.7189), ai-hallucination (0.713), ai-structured-output (0.709), ai-prompt-injection (0.6816), ai-chunking (0.6679) |
| `fullstack_web` | False | True | 5 | 5 | 1.0 | be-transactions (0.6254), fe-unit-test-components (0.6215), fe-react-rerenders (0.6161), fe-vue-vs-react (0.6158), fs-api-contract (0.6148) |
| `nurse_icu` | False | False | 0 | 0 | None | - |
| `data_analyst` | False | False | 0 | 0 | None | - |
| `challenge_react_negation` | True | True | 5 | 5 | 1.0 | fe-typescript-types (0.7004), fe-unit-test-components (0.6812), fe-vue-vs-react (0.6694), fe-react-rerenders (0.6597), fe-react-state (0.6531) |
| `challenge_node_mongo` | True | True | 5 | 3 | 0.6 | be-nosql-choice (0.6478), be-node-event-loop (0.6289), fs-auth-flow (0.672), gen-learn-new (0.6679), be-transactions (0.6139) |
| `challenge_go_grpc` | True | True | 5 | 4 | 0.8 | be-grpc-vs-rest (0.6793), be-go-concurrency (0.6579), be-transactions (0.6273), be-schema-migration (0.618), gen-db-or-stateless (0.6658) |
| `challenge_junior_ml` | True | True | 5 | 4 | 0.8 | ai-train-pipeline (0.6892), ai-model-serving (0.6672), ai-overfitting (0.6585), ai-model-eval-metrics (0.6362), gen-learn-new (0.6528) |
| `challenge_data_engineer` | True | False | 0 | 0 | None | - |
