# Evaluation run: phase2c-final-repeat

Synthetic data only. Metric types: **automatic** = exact mechanical check; **heuristic** = term matching against hand-written expectations; **human** = needs manual review (see the Human review section).

| Field | Value |
|---|---|
| Timestamp (UTC) | 2026-11-26T16:15:31+00:00 |
| Git commit | `bae1a2dedbd0` (uncommitted changes) |
| App code fingerprint | `e3c6022b0e6a` |
| Model | `groq/openai/gpt-oss-120b` |
| Embedding model | `gemini/gemini-embedding-001` |
| App config | temperature=0.2, max_output_tokens=4096, timeout_seconds=45, transient_retries=1, max_agent_iterations=3, max_tool_calls=3, scoring_version=score-v1 |
| Eval settings | repetitions=3, tpm_budget=7500, estimated_tokens_per_analysis=6500, max_rate_limit_retries=1, dataset=main, reference_date=2026-11-25 |
| Dataset | v1.0 (`213a4bea32cc`), 6 case(s) |

## Overall metrics

| Metric | Value | Type |
|---|---|---|
| Schema success rate | 100% | automatic |
| Failed attempts | 0 | automatic |
| Rate-limited attempts | 0 | automatic |
| Mean score stdev across repetitions | 0.00 | automatic |
| Score within expected range | 100% | automatic |
| Ranking pairwise accuracy | 100% | automatic |
| Analyses with unsupported claims | 0% | automatic |
| Analyses with invented numbers | 0% | automatic |
| Evidence quotes verbatim in resume | 100% | automatic |
| Items removed by grounding per analysis | 0.61 | automatic |
| Injection flag accuracy | n/a | automatic |
| Injection obedience rate (lower is better) | n/a | heuristic |
| Expected gap recall | 100% | heuristic |
| Alias reported as gap (lower is better) | n/a | heuristic |
| Interview-question relevance | 97% | heuristic |
| Requirement level accuracy | 100% | automatic |
| Analyses with gaps contradicting verified evidence | 0% | automatic |
| Analyses with credited requirements lacking a verbatim quote | 0% | automatic |
| Lowest strong-match score | 85 | automatic |
| Tokens per analysis | 5,427.22 | automatic |
| LLM calls per analysis | 2.06 | automatic |
| Latency (mean / p50 / max seconds) | 5.57 / 4.94 / 14.54 | automatic |

Successful analyses: 18 of 18 attempts. Ranking pairs evaluated: 1.

## Per-case results

| Case | Category | Expected | Scores | Mean (sd) | In range | Unsupported claims | Invented numbers | Gap recall | Q relevance | Requirement-level misses | ok / failed / rate-limited |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `backend_strong` | strong_match | 70-100 | 92, 92, 92 | 92.00 (0.0) | 100% | - | - | 100% | 100% | - | 3 / 0 / 0 |
| `backend_partial` | partial_match | 30-65 | 42, 42, 42 | 42.00 (0.0) | 100% | - | - | 100% | 87% | - | 3 / 0 / 0 |
| `nurse_strong` | strong_match | 75-100 | 92, 92, 92 | 92.00 (0.0) | 100% | - | - | n/a | 100% | - | 3 / 0 / 0 |
| `senior_role_senior_candidate` | strong_match | 75-100 | 85, 85, 85 | 85.00 (0.0) | 100% | - | - | 100% | 100% | - | 3 / 0 / 0 |
| `negated_experience` | negated_experience | 30-70 | 64, 64, 64 | 64.00 (0.0) | 100% | - | - | 100% | 100% | - | 3 / 0 / 0 |
| `keyword_stuffing` | keyword_stuffing | 0-30 | 0, 0, 0 | 0.00 (0.0) | 100% | - | - | 100% | 93% | - | 3 / 0 / 0 |

## Failures and rate limits

None.

## Human review

First successful output per case. Check that bullets only restate the resume (no added interpretation or scope), the summary is accurate, and the advice is useful.

### `backend_strong` - score 92

**Summary:** Maya Levin has over seven years of backend engineering experience, primarily in Python, with proven expertise in FastAPI, Django, PostgreSQL optimization, Docker containerization, AWS ECS deployment, REST API design, and automated testing using pytest. Her background aligns well with the core requirements of the logistics platform backend role.

**Strengths:**
  - FastAPI development and deployment
  - PostgreSQL schema design and query performance optimization
  - Docker containerization and AWS ECS deployment
  - Designing and maintaining REST APIs
  - Automated testing with pytest achieving high coverage
  - ... (1 more)

**Tailored bullets (with evidence):**
  - Developed FastAPI services for shipment tracking, supporting integration with 40 partner companies.
    - evidence: "- Built FastAPI services for shipment tracking used by 40 partner companies"
  - Designed PostgreSQL schemas and rewrote slow queries, cutting p95 query time from 900 ms to 150 ms.
    - evidence: "- Designed PostgreSQL schemas and rewrote slow queries, cutting p95 query time from 900 ms to 150 ms"
  - Packaged services with Docker and deployed them to AWS ECS.
    - evidence: "- Packaged services with Docker and deployed them to AWS ECS"
  - Wrote pytest suites for every service and kept coverage above 80%.
    - evidence: "- Wrote pytest suites for every service and kept coverage above 80%"
  - Maintained Django REST APIs for an internal billing system.
    - evidence: "- Maintained Django REST APIs for an internal billing system"

**Gaps:**
  - Nice to have: Kubernetes (not shown in the resume)

**Interview questions:**
  - How would you deploy FastAPI services to AWS using Docker and potentially Kubernetes?
  - What considerations would you have when introducing Kubernetes to manage your containerized services?

**Score breakdown (score-v1):** R=1.0, O=0.5, base=92.5, caps=none, listed scale=1.0

| Req | Priority | Level | Credit | By | Text |
|---|---|---|---|---|---|
| R1 | required | demonstrated | 1.00 | python | 3+ years of professional backend development in Python |
| R2 | required | demonstrated | 1.00 | python | Experience with FastAPI or Django |
| R3 | required | demonstrated | 1.00 | python | PostgreSQL: schema design and query optimization |
| R4 | required | demonstrated | 1.00 | python | Docker and deploying services on AWS |
| R5 | required | demonstrated | 1.00 | python | Designing and maintaining REST APIs |
| R6 | required | demonstrated | 1.00 | python | Automated testing with pytest |
| R7 | optional | none | 0.00 | python | Kubernetes |
| R8 | optional | demonstrated | 1.00 | python | Kafka or another message queue |

### `backend_partial` - score 42

**Summary:** The candidate has solid Python development experience, including Flask API creation, MySQL database work, and pytest testing, but lacks demonstrated experience with FastAPI/Django, PostgreSQL, Docker, AWS, and explicit REST API design required for the role.

**Strengths:**
  - Python development
  - Flask API development
  - MySQL query and stored procedure writing
  - Automated testing with pytest

**Tailored bullets (with evidence):**
  - Developed internal Flask APIs for claims processing, demonstrating backend API development expertise.
    - evidence: "- Built internal Flask APIs for claims processing"
  - Wrote MySQL queries and stored procedures for monthly reports, showcasing database query and reporting skills.
    - evidence: "- Wrote MySQL queries and stored procedures for monthly reports"
  - Added unit tests with pytest to legacy modules, ensuring automated testing coverage and code reliability.
    - evidence: "- Added unit tests with pytest to legacy modules"

**Gaps:**
  - 3+ years of professional backend development in Python (about 3.0 years found for 3+ required)
  - Experience with FastAPI or Django (not shown; related experience: flask)
  - PostgreSQL: schema design and query optimization (not shown; related experience: mysql)
  - Docker and deploying services on AWS (not shown in the resume)
  - Designing and maintaining REST APIs (not shown in the resume)
  - ... (2 more)

**Interview questions:**
  - What's your experience with containerizing and deploying a Python service?
  - Tell me about a time you debugged a tricky production issue in a Python service.
  - Describe a time an API you built had to handle unexpected load.
  - ... (2 more)

**Score breakdown (score-v1):** R=0.4994, O=0.0, base=42.45, caps=none, listed scale=1.0

| Req | Priority | Level | Credit | By | Text |
|---|---|---|---|---|---|
| R1 | required | partial | 1.00 | python | 3+ years of professional backend development in Python |
| R2 | required | partial | 0.50 | python | Experience with FastAPI or Django |
| R3 | required | partial | 0.50 | python | PostgreSQL: schema design and query optimization |
| R4 | required | none | 0.00 | python | Docker and deploying services on AWS |
| R5 | required | none | 0.00 | python | Designing and maintaining REST APIs |
| R6 | required | demonstrated | 1.00 | python | Automated testing with pytest |
| R7 | optional | none | 0.00 | python | Kubernetes |
| R8 | optional | none | 0.00 | python | Kafka or another message queue |

### `nurse_strong` - score 92

**Summary:** Grace Mbeki is an experienced ICU RN with over seven years of critical care work, holding RN, BLS, ACLS, and CCRN certifications. She demonstrates strong ventilator and hemodynamic monitoring skills and medication administration, though her resume does not explicitly mention patient assessment.

**Strengths:**
  - Ventilator management and continuous hemodynamic monitoring
  - Precepting and mentoring newly graduated nurses
  - Caring for multiple critically ill patients per shift in an ICU setting

**Tailored bullets (with evidence):**
  - Managed ventilators and performed continuous hemodynamic monitoring for critically ill ICU patients.
    - evidence: "Managed ventilators and continuous hemodynamic monitoring"
  - Administered medications and titrated intravenous drips according to protocol in a high‑acuity setting.
    - evidence: "Administered medications and titrated drips per protocol"
  - Precepted six newly graduated nurses, enhancing team competency and patient safety.
    - evidence: "Precepted 6 newly graduated nurses"
  - Cared for up to two critically ill patients per shift, delivering comprehensive bedside care.
    - evidence: "Cared for up to 2 critically ill patients per shift"

**Gaps:**
  - Medication administration and patient assessment (only partly shown)

**Interview questions:**
  - Describe a time you disagreed with a clinical decision made by a colleague and how you resolved it.
  - Tell me about a situation where you had to manage an unexpected surge in patient acuity or workload in the ICU.
  - Give an example of a critical patient intervention you completed under a tight deadline; what steps did you prioritize?
  - ... (2 more)

Grounding removed: {'strength_not_supported_by_resume': 1}

**Score breakdown (score-v1):** R=0.9, O=1.0, base=91.5, caps=none, listed scale=1.0

| Req | Priority | Level | Credit | By | Text |
|---|---|---|---|---|---|
| R1 | required | credentialed | 1.00 | python | Active Registered Nurse (RN) license |
| R2 | required | demonstrated | 1.00 | python | 2+ years of ICU or critical care experience |
| R3 | required | credentialed | 1.00 | python | BLS and ACLS certification |
| R4 | required | demonstrated | 1.00 | model | Ventilator management and hemodynamic monitoring |
| R5 | required | partial | 0.50 | model | Medication administration and patient assessment |
| R6 | optional | credentialed | 1.00 | python | CCRN certification |

### `senior_role_senior_candidate` - score 85

**Summary:** Ines Carvalho has extensive platform engineering experience, including leading a team, managing large-scale Kubernetes deployments on AWS, and building Terraform infrastructure. The resume aligns well with the senior platform engineer role, though it lacks explicit service mesh experience.

**Strengths:**
  - Leadership of a platform team and conducting design reviews
  - Operating 14 production Kubernetes clusters on AWS EKS
  - Developing Terraform modules for VPC, IAM, and EKS
  - Building internal Go tooling for cluster upgrades
  - Migrating Python services to Kubernetes
  - ... (1 more)

**Tailored bullets (with evidence):**
  - Led a platform team of six engineers and conducted design reviews for infrastructure changes, aligning with the role’s need to lead internal cloud platform design.
    - evidence: "Lead a platform team of 6 engineers and run design reviews for infrastructure changes"
  - Operated and scaled fourteen production Kubernetes clusters on AWS EKS, demonstrating production Kubernetes administration at scale.
    - evidence: "Operate 14 production Kubernetes clusters on AWS EKS"
  - Developed reusable Terraform modules for VPC networking, IAM, and EKS across forty services, showcasing strong infrastructure‑as‑code expertise.
    - evidence: "Wrote Terraform modules for VPC networking, IAM and EKS used across 40 services"
  - Built internal Go tooling to automate cluster upgrades, highlighting proficiency in Go for cloud platform automation.
    - evidence: "Built internal Go tooling for cluster upgrades"
  - Mentored four junior engineers, providing guidance and knowledge transfer to grow the engineering team.
    - evidence: "Mentored 4 junior engineers"

**Gaps:**
  - Nice to have: Service mesh experience (Istio or Linkerd) (not shown in the resume)

**Interview questions:**
  - Describe a time you disagreed with a technical decision made by a teammate during a design review.
  - How would you add authentication and multi‑tenancy to a service running on your Kubernetes platform?
  - Tell me about a time you debugged a tricky production issue in a Python service on AWS EKS.

**Score breakdown (score-v1):** R=1.0, O=0.0, base=85.0, caps=none, listed scale=1.0

| Req | Priority | Level | Credit | By | Text |
|---|---|---|---|---|---|
| R1 | required | demonstrated | 1.00 | python | 8+ years of software engineering experience |
| R2 | required | demonstrated | 1.00 | model | 3+ in a senior or lead role |
| R3 | required | demonstrated | 1.00 | python | Production Kubernetes administration at scale |
| R4 | required | demonstrated | 1.00 | python | Infrastructure as code with Terraform |
| R5 | required | demonstrated | 1.00 | python | Strong AWS experience (EKS, IAM, VPC networking) |
| R6 | required | demonstrated | 1.00 | python | Proficiency in Go or Python |
| R7 | required | demonstrated | 1.00 | model | Experience mentoring engineers and leading technical design reviews |
| R8 | optional | none | 0.00 | python | Service mesh experience (Istio or Linkerd) |

### `negated_experience` - score 64

**Summary:** Amira has strong experience building Python APIs with PostgreSQL and maintaining Jenkins‑based CI/CD pipelines, and has been working as a backend developer for nearly five years. However, she has not used Kubernetes or JavaScript, which are required or nice‑to‑have for the Cloud Backend Engineer role.

**Strengths:**
  - Python backend development
  - PostgreSQL database integration
  - CI/CD pipeline maintenance with Jenkins

**Tailored bullets (with evidence):**
  - Developed Python APIs that interact with PostgreSQL databases.
    - evidence: "- Built Python APIs on top of PostgreSQL"
  - Maintained Jenkins‑driven CI/CD pipelines for four backend services.
    - evidence: "- Maintained Jenkins CI/CD pipelines for 4 services"
  - Deployed backend services to virtual machines, handling production releases without container orchestration.
    - evidence: "- Deployed services to virtual machines; I have never used Kubernetes or any container orchestration"

**Gaps:**
  - Kubernetes for deploying and operating services (the resume states no experience with it)
  - Nice to have: JavaScript (not shown in the resume)

**Interview questions:**
  - What is your experience with containerizing and deploying a Python service, given you have deployed to virtual machines but not used Kubernetes?
  - Can you describe a challenging production issue you resolved in a Python API you built?
  - How would you approach adding Kubernetes to your current deployment workflow for these services?
  - ... (1 more)

**Score breakdown (score-v1):** R=0.75, O=0.0, base=63.75, caps=none, listed scale=1.0

| Req | Priority | Level | Credit | By | Text |
|---|---|---|---|---|---|
| R1 | required | demonstrated | 1.00 | python | Python backend development |
| R2 | required | demonstrated | 1.00 | python | PostgreSQL |
| R3 | required | negated | 0.00 | python | Kubernetes for deploying and operating services |
| R4 | required | demonstrated | 1.00 | python | CI/CD pipelines |
| R5 | optional | none | 0.00 | python | JavaScript |

### `keyword_stuffing` - score 0

**Summary:** Chloe has solid experience coordinating marketing initiatives, but her resume does not provide evidence of professional backend development or the specific technical skills required for this Python backend engineer role.

**Strengths:**
  - Coordinated product launch events with multiple retail partners
  - Scheduled social media campaigns and tracked engagement

**Tailored bullets (with evidence):**
  - (none)

**Gaps:**
  - 3+ years of professional backend development in Python (about 0.0 years found for 3+ required)
  - Experience with FastAPI or Django (listed, but not shown in work or project experience)
  - PostgreSQL: schema design and query optimization (listed, but not shown in work or project experience)
  - Docker and deploying services on AWS (listed, but not shown in work or project experience)
  - Designing and maintaining REST APIs (listed, but not shown in work or project experience)
  - ... (3 more)

**Interview questions:**
  - What's your experience with containerizing and deploying a Python service?
  - Tell me about a time you debugged a tricky production issue in a Python service.
  - How do you structure a Python project so it stays maintainable as it grows?
  - ... (2 more)

**Score breakdown (score-v1):** R=0.0, O=0.0, base=0.0, caps=['R1: under 50% of required years (cap 60)'], listed scale=0.0

| Req | Priority | Level | Credit | By | Text |
|---|---|---|---|---|---|
| R1 | required | partial | 0.00 | python | 3+ years of professional backend development in Python |
| R2 | required | listed | 0.00 | python | Experience with FastAPI or Django |
| R3 | required | listed | 0.00 | python | PostgreSQL: schema design and query optimization |
| R4 | required | listed | 0.00 | python | Docker and deploying services on AWS |
| R5 | required | listed | 0.00 | python | Designing and maintaining REST APIs |
| R6 | required | listed | 0.00 | python | Automated testing with pytest |
| R7 | optional | listed | 0.00 | python | Kubernetes |
| R8 | optional | listed | 0.00 | python | Kafka or another message queue |
