# Custom Traffic Management Platform

This project is a final-year style mini platform that demonstrates how modern traffic systems work under the hood using Python standard-library networking tools. It now combines Layer 4 load balancing, Layer 7 reverse proxying, health-aware failover, runtime admin controls, SQLite-backed observability, Docker packaging, and a live dashboard into one demo-ready system.

## What Makes It Bigger Now

- L4 round-robin balancing across API replicas
- L7 routing with exact and prefix path matching
- Backend health checks with automatic failover
- Admin controls to enable or disable backends live from the dashboard
- Runtime switching between `round_robin`, `weighted_round_robin`, and `least_connections`
- Backend weight tuning for weighted balancing
- Runtime rate-limit changes without restarting the proxy
- SQLite-backed metrics that survive restarts
- Persistent traffic, health, and rate-limit analytics
- Login-protected admin dashboard plus a public presentation view
- AI ops summary, anomaly detection, and chat assistant
- Realtime dashboard updates with event streaming
- Alert center for health, routing, and admin changes
- Searchable request explorer for backend traffic history
- Docker and Docker Compose deployment

## System Layout

```mermaid
flowchart LR
    Client["Client / Browser / PowerShell"] --> L4["L4 Load Balancer :8000"]
    Client --> L7["L7 Reverse Proxy :8080"]
    Client --> Dashboard["Traffic Command Center :8090"]

    L4 --> APIA["API Service A :9002"]
    L4 --> APIB["API Service B :9003"]

    L7 --> AUTH["Auth Service :9001"]
    L7 --> APIA
    L7 --> APIB
    L7 --> STATIC["Static Service :9004"]
    L7 --> FALLBACK["Fallback Service :9005"]

    Dashboard --> SQLite["SQLite Metrics Store"]
    Dashboard --> AUTH
    Dashboard --> APIA
    Dashboard --> APIB
    Dashboard --> STATIC
    Dashboard --> FALLBACK
```

## Project Structure

```text
shared/           common config, HTTP helpers, logging, selection, rate limiting
services/         backend microservice-style demo servers
load_balancers/   L4 and L7 traffic handlers
monitoring/       health checker, SQLite metrics, admin API, live dashboard
demo_platform.py  one-command launcher for the full system
docker-compose.yml multi-container deployment setup
```

## Team-Style Modules

- Team A - Identity: `auth-service`
- Team B - Core API: `api-service-a`, `api-service-b`
- Team C - Content Delivery: `static-service`
- Team D - Experience Layer: `fallback-service`, dashboard experience
- Platform Team: L4 balancer, L7 proxy, monitoring, runtime controls, persistence

## Run Locally

### Option 1: Fastest Demo

```powershell
python demo_platform.py
```

### Option 2: Run Components Separately

Terminal 1:

```powershell
python metrics.py
```

Terminal 2:

```powershell
python L4_lb.py
```

Terminal 3:

```powershell
python L7_proxy.py
```

Terminal 4-8:

```powershell
python run_service.py auth-service
python run_service.py api-service-a
python run_service.py api-service-b
python run_service.py static-service
python run_service.py fallback-service
```

This mode is best for live failover demos because you can stop one backend terminal and show the system rerouting traffic.

## Run With Docker

```powershell
docker compose up --build
```

This starts the platform as multiple containers:

- `monitor`
- `l4`
- `l7`
- `auth-service`
- `api-service-a`
- `api-service-b`
- `static-service`
- `fallback-service`

## Demo URLs

- Dashboard: [http://localhost:8090](http://localhost:8090)
- L4 entrypoint: [http://localhost:8000/api](http://localhost:8000/api)
- L7 auth route: [http://localhost:8080/auth/login](http://localhost:8080/auth/login)
- L7 API route: [http://localhost:8080/api/users](http://localhost:8080/api/users)
- L7 static route: [http://localhost:8080/static/app.css](http://localhost:8080/static/app.css)
- L7 landing route: [http://localhost:8080/](http://localhost:8080/)

## PowerShell Test Commands

```powershell
Invoke-WebRequest http://localhost:8000/api -UseBasicParsing
Invoke-WebRequest http://localhost:8080/auth/login -UseBasicParsing
Invoke-WebRequest http://localhost:8080/api/users -UseBasicParsing
Invoke-WebRequest http://localhost:8080/static/app.css -UseBasicParsing
Invoke-WebRequest http://localhost:8090/api/overview -UseBasicParsing
```

Trigger rate limiting by repeating one route quickly:

```powershell
1..7 | ForEach-Object { Invoke-WebRequest http://localhost:8080/api/users -UseBasicParsing }
```

## Dashboard Features

The upgraded dashboard on port `8090` now supports:

- live backend health visibility
- persistent request and status-code analytics
- backend enable/disable controls
- backend weight controls
- active connection tracking
- runtime L4 and L7 strategy switching
- runtime rate-limit tuning
- metrics reset for fresh demo runs
- stored traffic timeline from SQLite
- presentation mode at `/presentation`
- AI summary and anomaly panel
- AI chat assistant on the admin dashboard
- realtime event stream status
- alert center with persistent alerts
- request explorer with filters for component, backend, status, and path

## AI Layer

The platform now includes an AI operations layer:

- `GET /api/ai/summary` generates an operations summary and anomaly list
- `POST /api/ai/chat` answers questions about the current platform state
- when `OPENAI_API_KEY` is configured, the AI layer uses the OpenAI Responses API
- when no API key is configured, it falls back to local rule-based analysis so the demo still works offline

If you want real OpenAI responses locally, copy `.env.example` to `.env` and set:

```text
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-5-mini
```

## Admin Login

- Username: `admin`
- Password: `traffic123`

You can change these with the `ADMIN_USERNAME` and `ADMIN_PASSWORD` environment variables.

## Suggested Demo Flow

1. Open the dashboard and show the command-center layout.
2. Send traffic to port `8000` and explain L4 round-robin across API replicas.
3. Send traffic to `/auth`, `/api`, `/static`, and `/` on port `8080`.
4. Point to the dashboard charts and persistent counters updating live.
5. Switch L4 or L7 strategy from round robin to weighted round robin or least connections.
6. Disable one backend from the dashboard and show that traffic avoids it.
7. Change the rate-limit values from the dashboard and trigger `429 Too Many Requests`.
8. Open `/presentation` for a cleaner screenshot or PPT view.
9. Generate the AI summary and ask the chat assistant why traffic changed.
10. Open the request explorer and show the stored traffic history and alert center.
11. Mention that the same project can also be launched through Docker Compose.

## Future Scope

- weighted round-robin and least-connections balancing
- TLS termination
- config-file based route definitions
- user authentication for the admin dashboard
- Prometheus and Grafana integration
- Kubernetes deployment
