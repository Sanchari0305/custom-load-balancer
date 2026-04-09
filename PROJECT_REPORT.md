# CUSTOM TRAFFIC MANAGEMENT PLATFORM

Project report in partial fulfillment of the requirement for the award of the degree of

Bachelor of Technology

in

Computer Science & Engineering

Submitted By

- `[Student Name 1]` - University Roll No.: `[Roll No. 1]`
- `[Student Name 2]` - University Roll No.: `[Roll No. 2]`
- `[Student Name 3]` - University Roll No.: `[Roll No. 3]`
- `[Student Name 4]` - University Roll No.: `[Roll No. 4]`
- `[Student Name 5]` - University Roll No.: `[Roll No. 5]`
- `[Student Name 6]` - University Roll No.: `[Roll No. 6]`

Department of Computer Science & Engineering

`[College Name]`

`[College Address]`

---

# CERTIFICATE

This is to certify that the project titled **"Custom Traffic Management Platform: Design and Implementation of Layer-4 and Layer-7 Load Balancing, Realtime Monitoring, and AI-Assisted Operations"** submitted by `[Student Name 1]`, `[Student Name 2]`, `[Student Name 3]`, `[Student Name 4]`, `[Student Name 5]`, and `[Student Name 6]`, students of `[College Name]`, in partial fulfillment of the requirement for the degree of Bachelor of Technology in Computer Science & Engineering, is a bonafide work carried out by them under the supervision and guidance of `[Guide Name 1]` and `[Guide Name 2]` during the 6th Semester of the academic session `[Academic Session]`. The work presented in this report is original, has not been submitted elsewhere for any other degree or diploma, and has been found satisfactory for academic submission and evaluation.

---

# ACKNOWLEDGEMENT

We express our sincere gratitude to all those who helped us complete this project successfully. Their technical support, academic guidance, and encouragement played an important role in both the development and documentation of this work.

We are especially thankful to our guides, `[Guide Name 1]` and `[Guide Name 2]`, for their valuable suggestions, constructive feedback, and continuous mentorship throughout the course of the project. Their guidance helped us refine the problem statement, improve the implementation, and present the project in a more organized and practical form.

We are also grateful to the Department of Computer Science & Engineering, `[College Name]`, for providing the environment, facilities, and opportunity required to carry out this work. The departmental support encouraged us to approach the project not merely as a coding task, but as a full system-design exercise involving networking, monitoring, persistence, and operations.

Finally, we thank our family members, classmates, and friends for their motivation, patience, and support during the completion of this project report.

---

# TABLE OF CONTENTS

- ABSTRACT
- CHAPTER 1: INTRODUCTION
  - 1.1 Background and Motivation
  - 1.2 Objectives of the Project
  - 1.3 Scope of the Project
- CHAPTER 2: LITERATURE SURVEY
  - 2.1 Related Work
  - 2.2 Research Gap
- CHAPTER 3: PROBLEM STATEMENT
  - 3.1 Challenges in Traffic Management
  - 3.2 Need for a Custom Platform
- CHAPTER 4: PROPOSED SOLUTION
  - 4.1 System Architecture
  - 4.2 Module Description
  - 4.3 Technologies Used
- CHAPTER 5: EXPERIMENTAL SETUP AND RESULT ANALYSIS
  - 5.1 Development Environment
  - 5.2 Test Scenarios
  - 5.3 Result Analysis
- CHAPTER 6: CONCLUSION AND FUTURE SCOPE
  - 6.1 Summary of Findings
  - 6.2 Scope for Future Work
- BIBLIOGRAPHY

---

# ABSTRACT

Modern applications are no longer served by a single server process. They are usually composed of multiple services, replicas, and gateways that must distribute traffic intelligently, remain available during failure, and provide enough visibility for operators to understand what is happening inside the system. For students, these concepts are often taught separately through theory, while enterprise tools hide much of the internal behavior. As a result, there is a gap between conceptual understanding and practical demonstration.

This project, **Custom Traffic Management Platform**, addresses that gap by building an educational yet feature-rich traffic platform in Python. The platform combines Layer-4 load balancing, Layer-7 reverse proxy routing, backend health monitoring, rate limiting, realtime observability, persistent metrics, admin controls, and AI-assisted operational insight within one integrated system. The architecture includes multiple backend services, a transport-layer load balancer, an application-layer proxy, a monitoring and control server, an SQLite-backed analytics store, and a public presentation view designed for academic demonstration.

The implemented system supports multiple routing strategies such as round robin, weighted round robin, and least connections. It provides automatic failover when a backend becomes unhealthy, stores traffic and alert history persistently, and exposes a login-protected admin dashboard for runtime controls such as enabling or disabling backends, changing weights, and adjusting rate limits. A local AI operations layer summarizes system behavior, highlights anomalies, and supports a chat-style analysis interface. An optional OpenAI integration can be enabled for richer AI responses when an API key is configured.

Experimental evaluation confirms that the platform successfully distributes traffic, routes requests to correct services, avoids unhealthy backends, enforces rate limiting, streams live status updates, records alerts and request history, and remains suitable for a clear final-year demonstration. The project therefore serves as both a strong educational prototype and a solid systems project that combines ideas from networking, distributed systems, monitoring, persistence, DevOps, and AI-assisted operations.

---

# CHAPTER 1: INTRODUCTION

## 1.1 Background and Motivation

The rapid growth of web applications and service-oriented systems has made traffic management a fundamental part of modern computing. Real-world applications rarely rely on a single server instance. Instead, they are composed of multiple services and replicas that must coordinate to provide high availability, fault tolerance, and better response handling. To achieve this, systems commonly use load balancers, reverse proxies, health monitors, and observability tools.

Layer-4 load balancing works at the transport level and makes forwarding decisions mainly on the basis of network endpoints such as IP addresses and ports. It is useful for distributing requests or connections across similar replicas without needing to inspect application-layer semantics. Layer-7 reverse proxying works at the HTTP or application layer and can route requests using richer information such as URL paths, request methods, headers, and query parameters. Together, Layer-4 and Layer-7 components form the traffic-handling backbone of many modern systems.

Although industrial platforms such as NGINX, HAProxy, API gateways, and cloud load balancers provide production-grade implementations, they also hide the internal decision-making process behind configuration files and managed services. For academic learning, this can reduce visibility into routing logic, failure handling, and system state changes. The motivation of this project is therefore to build a simplified but meaningful platform from scratch, so that students can clearly see how requests flow, how failures are handled, and how monitoring and control interfaces support operations.

The project was also motivated by the need to create a final-year demonstration that looks broad, integrated, and practically relevant. Rather than presenting isolated features, this platform brings together traffic distribution, route-aware forwarding, health monitoring, persistence, admin control, and AI-assisted analysis within one coherent system. This makes the project suitable not only for learning but also for technical presentation and viva discussion.

## 1.2 Objectives of the Project

The main objectives of the project are as follows:

- To design and implement a custom Layer-4 load balancer using Python.
- To design and implement a Layer-7 reverse proxy with exact and prefix path-based routing.
- To build multiple backend services that simulate a microservice-style application.
- To monitor service health continuously and perform automatic failover.
- To support multiple load-balancing strategies such as round robin, weighted round robin, and least connections.
- To implement request rate limiting for traffic control and abuse prevention.
- To provide a live monitoring dashboard with backend status, request metrics, alerts, and admin controls.
- To store operational metrics and request history persistently using SQLite.
- To add an AI-assisted operations layer that summarizes system behavior and highlights anomalies.
- To package the system in a way that is suitable for final-year demonstration and future extension.

## 1.3 Scope of the Project

The scope of the project is focused on a local, educational deployment implemented primarily with Python standard-library networking and persistence modules. The system is designed to run on a single machine using multiple ports and threads, making it easy to demonstrate in a laboratory or classroom environment. It includes a login-protected admin dashboard, an SQLite-based local metrics store, and Docker-based packaging for presentation and portability.

The project intentionally emphasizes clarity, modularity, and demonstrability over large-scale production hardening. Features such as global deployment, multi-host orchestration, TLS termination, service mesh integration, advanced access control, and full cloud-native automation are outside the current scope. However, the architecture leaves room for future extension toward those areas.

---

# CHAPTER 2: LITERATURE SURVEY

## 2.1 Related Work

Load balancing and reverse proxying have long been recognized as essential techniques for scalable networked systems. Early client-server systems often depended on a single application server, which created bottlenecks and reduced availability. As demand increased, administrators adopted techniques such as round-robin traffic distribution to spread load across multiple backend nodes. This marked the beginning of practical load balancing in web infrastructure.

Industrial systems such as NGINX and HAProxy significantly expanded the capabilities of traffic-management platforms. They introduced support for Layer-4 and Layer-7 routing, weighted balancing, failover logic, health checks, logging, and policy enforcement. Cloud vendors later exposed these ideas through managed load balancers, API gateways, and ingress controllers, reducing operational effort for large-scale systems.

At the same time, observability became a major area of interest. Tools such as centralized log collectors, metrics dashboards, and alerting stacks showed that routing decisions alone are not enough; operators also need visibility into request flow, failure events, and system state over time. This led to the rise of monitoring platforms, dashboards, and integrated observability solutions in production systems.

More recently, AIOps and intelligent monitoring approaches have become relevant in both research and industry. These approaches use pattern analysis, anomaly detection, summarization, and assistant-style interfaces to help operators understand system state more quickly. While many enterprise tools now offer AI-assisted incident analysis, student projects rarely combine traffic management with observability and AI insight in a single educational implementation.

## 2.2 Research Gap

Most educational implementations of load balancing focus only on one feature, such as TCP forwarding or HTTP routing. They often omit several capabilities that are important in real systems, including:

- integration of both Layer-4 and Layer-7 traffic management
- continuous backend health monitoring
- automatic failover
- runtime operational controls
- persistent metrics and request history
- live alerts and observability dashboards
- AI-assisted interpretation of system behavior

As a result, students may understand the theory of individual concepts but do not get a complete system-level view of how traffic management, resilience, and monitoring work together. There is therefore a need for a platform that remains simple enough for academic understanding while still exposing a broader, more realistic operating model.

This project addresses that gap by developing a unified demonstration platform that integrates load balancing, reverse proxying, health checks, rate limiting, persistent analytics, live control interfaces, and AI-assisted operational analysis within one modular architecture.

---

# CHAPTER 3: PROBLEM STATEMENT

## 3.1 Challenges in Traffic Management

Designing an effective traffic-management platform requires solving several problems at the same time. The major challenges are listed below:

- **Uneven load distribution:** When traffic is not balanced properly, some servers become overloaded while others remain underutilized.
- **Service failure:** If traffic continues to be routed to a failed or unhealthy backend, client requests begin to fail.
- **Lack of route awareness:** Simple forwarders cannot differentiate between application concerns such as authentication, API access, or static-content delivery.
- **Lack of visibility:** Without metrics, logs, alerts, and dashboards, it becomes difficult to understand the behavior of the system during traffic surges or failures.
- **Runtime inflexibility:** Static systems do not allow operators to change strategy, disable a backend, or adjust rate limits during execution.
- **Absence of historical insight:** When traffic data is not stored, the system cannot support trend analysis, request search, or post-event review.
- **Complexity for learners:** Production tools are powerful but often too abstract for students who want to learn the internal routing and monitoring logic.

## 3.2 Need for a Custom Platform

The identified challenges make it clear that a custom educational platform is useful for both learning and demonstration. Such a platform should allow students to observe traffic flow directly, understand backend selection logic, see health checks in action, and visualize the effect of control-plane decisions such as disabling a backend or changing the balancing strategy.

The platform should also go beyond basic routing by including persistent storage, runtime configuration, alerts, and a simple AI-assisted explanation layer. This gives the project more practical relevance and allows it to represent a broader systems perspective. In a final-year academic setting, this kind of integrated implementation provides stronger value than a narrowly scoped prototype because it demonstrates architecture, operations, persistence, and intelligent analysis in one project.

---

# CHAPTER 4: PROPOSED SOLUTION

## 4.1 System Architecture

The proposed solution is a modular **Custom Traffic Management Platform** organized into five logical layers:

1. **Backend Services Layer**
   This layer contains multiple backend services that simulate application modules:
   - `auth-service`
   - `api-service-a`
   - `api-service-b`
   - `static-service`
   - `fallback-service`

2. **Traffic Management Layer**
   This layer contains:
   - a Layer-4 load balancer on port `8000`
   - a Layer-7 reverse proxy on port `8080`

   The Layer-4 component distributes API traffic across replicas using selectable strategies. The Layer-7 proxy routes requests to specific services based on exact or prefix path matching.

3. **Monitoring and Control Layer**
   A monitoring server runs on port `8090`. It performs periodic health checks, maintains backend state, exposes a dashboard, provides a public presentation view, and accepts runtime admin actions such as strategy changes, backend enable or disable, weight updates, and rate-limit adjustments.

4. **Persistence Layer**
   SQLite is used to store traffic events, rate-limit events, health changes, alerts, backend settings, and runtime configuration. This persistence layer allows the platform to preserve observability information across restarts and supports request exploration and historical analysis.

5. **AI Operations Layer**
   An AI ops engine analyzes the current platform snapshot, generates summaries, identifies anomalies, and answers admin questions through a chat-style interface. The system supports a local rule-based fallback mode and optional remote OpenAI-powered responses when configured.

The architecture provides a good balance between educational transparency and system breadth. It also maps naturally to a group-project presentation because different members can explain different layers of the system.

## 4.2 Module Description

### Backend Services

Each backend service is implemented as a lightweight HTTP server that returns a distinctive response. This makes routing behavior easy to verify during live demonstration. The services include health endpoints and support optional delayed responses to simulate long-running requests for least-connections testing.

### Layer-4 Load Balancer

The Layer-4 load balancer accepts incoming requests and forwards them to healthy API replicas. Unlike a simple forwarder, it supports three runtime-selectable strategies:

- round robin
- weighted round robin
- least connections

The strategy can be changed live from the admin dashboard. The balancer also tracks active connections so that adaptive routing behavior can be demonstrated clearly.

### Layer-7 Reverse Proxy

The Layer-7 proxy parses incoming HTTP requests and routes them according to configured paths. Examples include:

- `/auth/*` to `auth-service`
- `/api/*` to API replicas
- `/static/*` to `static-service`
- `/` and fallback paths to `fallback-service`

It supports exact and prefix route matching, returns custom `404` responses for unknown paths, returns `503` when no healthy backend exists, and applies rate limiting per client and path.

### Selection and Routing Logic

Backend selection is handled through a shared strategy module so that traffic policies remain consistent across the platform. The strategy engine uses backend health, enabled status, configured weight, and active-connection count while making decisions. This shared logic makes the system easier to maintain and helps keep behavior consistent between the balancer and the proxy.

### Monitoring Server and Admin Dashboard

The monitoring server acts as the command center of the platform. It continuously performs health checks, updates backend status, aggregates metrics, and serves:

- a login-protected admin dashboard
- a public presentation dashboard
- an overview API for internal communication
- runtime admin APIs for backend and configuration changes
- an event stream for realtime dashboard updates

The admin dashboard allows users to:

- view service health and request statistics
- enable or disable backends
- change backend weights
- switch L4 and L7 strategies
- tune rate-limiting thresholds
- reset runtime metrics before demonstration

### SQLite Metrics and Alert Store

The platform stores traffic events, status-code counts, rate-limit hits, health changes, and alerts in SQLite. This makes the system more realistic and allows historical inspection beyond in-memory counters. The persistent store is also used to keep backend admin settings and runtime configuration.

### Alert Center and Request Explorer

The monitoring layer includes an alert center for events such as backend recovery, backend failure, server-side errors, and administrative changes. It also includes a searchable request explorer that allows filtering by component, backend, status code, and path. These features make the project feel closer to a small operations console.

### AI Operations Engine

The AI layer provides:

- summary generation for current platform state
- anomaly detection for failures, spikes, and imbalances
- a chat-style assistant for admin questions

When an API key is not configured, the system uses a local rule-based fallback so that the feature remains usable offline. When configured, the platform can use the OpenAI Responses API for richer responses. This makes the project academically interesting because it links systems monitoring with applied AI.

### Deployment and Packaging

The complete platform can be launched through a one-command Python launcher for quick demonstration. It also includes Docker and Docker Compose packaging so that the same system can be presented as a multi-container deployment, increasing its practical relevance.

## 4.3 Technologies Used

The following technologies and concepts were used in the project:

- Python 3.12
- `socket` for low-level network communication
- `threading` for concurrent request handling and background health checks
- `http.server` for lightweight backend HTTP services
- `sqlite3` for persistent metrics and configuration storage
- `urllib` and JSON processing for optional AI integration
- Server-Sent Events for realtime dashboard updates
- HTML, CSS, and JavaScript for the monitoring dashboard
- Docker and Docker Compose for packaging and multi-service execution

The project avoids heavyweight web frameworks and complex infrastructure dependencies in order to keep the internal logic transparent, educational, and easy to explain.

---

# CHAPTER 5: EXPERIMENTAL SETUP AND RESULT ANALYSIS

## 5.1 Development Environment

The project was developed and tested on a local machine with the following environment:

- Operating System: Windows 10/11
- Language: Python 3.12
- Architecture Style: Multi-threaded local services
- Layer-4 Load Balancer Port: `8000`
- Layer-7 Reverse Proxy Port: `8080`
- Monitoring Dashboard Port: `8090`
- Backend Service Ports: `9001`, `9002`, `9003`, `9004`, `9005`
- Persistent Store: `platform_metrics.db` using SQLite

The complete platform can be started using:

```powershell
python demo_platform.py
```

For separate-service demonstrations, the components can also be started in different terminals using the wrapper scripts for metrics, Layer-4, Layer-7, and backend services. This mode is especially useful when demonstrating live failover by stopping one service manually.

The platform also supports Docker execution using:

```powershell
docker compose up --build
```

## 5.2 Test Scenarios

The following scenarios were used to evaluate the behavior and presentation value of the system:

### Test 1: Layer-4 Round-Robin Distribution

Requests were sent to the Layer-4 endpoint on port `8000`. When both API replicas were healthy and enabled, the balancer distributed traffic alternately across `api-service-a` and `api-service-b`.

### Test 2: Layer-7 Route-Based Forwarding

Requests were sent to:

- `/auth/login`
- `/api/users`
- `/static/app.css`
- `/`

The Layer-7 proxy forwarded each request to the correct backend according to the configured routing table.

### Test 3: Health Check and Automatic Failover

One API replica was disabled or stopped during execution. After the next health-check cycle, the monitoring layer marked it unhealthy and subsequent traffic was redirected only to healthy replicas. This verified failover behavior for both Layer-4 and Layer-7 routing.

### Test 4: Rate Limiting

Repeated requests were sent rapidly to `/api/users`. Requests within the allowed threshold were served normally, while later requests within the same window returned `429 Too Many Requests`.

### Test 5: Weighted Round-Robin Strategy

The backend weight of `api-service-a` was kept higher than `api-service-b`, and the Layer-4 strategy was set to `weighted_round_robin`. The observed traffic pattern showed that the heavier backend received a larger share of requests.

### Test 6: Least-Connections Strategy

Delayed requests were generated using a query such as `?delay=3`, and the least-connections strategy was enabled. The platform selected the backend with fewer active requests, confirming that connection-aware balancing worked as intended.

### Test 7: Admin Dashboard and Access Control

The admin dashboard was tested for successful login, runtime strategy updates, backend enable or disable, weight changes, rate-limit changes, and protection of admin-only APIs such as the request explorer and AI chat endpoint.

### Test 8: Realtime Monitoring and Alerts

The dashboard was observed during traffic generation and backend state changes. Realtime event streaming, persistent alerts, recent platform events, and request counters updated successfully without requiring a full page reload.

### Test 9: AI Summary and Assistant

The AI summary panel was used to generate a concise explanation of current platform status. The chat assistant was also tested with platform questions such as backend health, balancing strategy, and rate limiting. The local fallback mode worked correctly without requiring external connectivity.

## 5.3 Result Analysis

The results show that the platform fulfills both its technical and academic goals. It is not limited to simple forwarding but behaves like a compact traffic-control and observability system.

### Observed Results

- The Layer-4 balancer distributed traffic successfully across available API replicas.
- The weighted round-robin strategy showed visible traffic preference based on configured weights.
- The least-connections strategy responded appropriately under delayed concurrent requests.
- The Layer-7 proxy correctly routed requests to auth, API, static, and fallback services.
- Health checks detected unavailable services and prevented further routing to them.
- Rate limiting produced visible `429` responses after repeated rapid requests.
- The dashboard displayed health, traffic counters, alerts, strategy state, and request history correctly.
- Admin-only routes remained protected by login checks.
- SQLite persistence preserved metrics and alerts across runtime sessions.
- The AI operations layer produced usable summaries and anomaly explanations even without a remote API dependency.

### Interpretation

These outcomes confirm that the system is both functionally correct and presentation-ready. From a systems perspective, the most important achievement is the integration of several concepts that are often implemented separately:

- low-level networking
- HTTP routing
- backend state management
- observability
- persistence
- control-plane actions
- AI-assisted interpretation

This integrated behavior is particularly useful for a final-year project because it allows examiners to ask questions from multiple subjects while still referring to one unified implementation. The project also demonstrates good modular design, since each major responsibility is separated into services, load-balancer modules, shared logic, and monitoring components.

### Summary Table of Key Observations

- **L4 Distribution:** Successful balancing across API replicas.
- **Weighted Routing:** Higher-weight backend received more requests.
- **Least Connections:** Delayed requests were routed adaptively.
- **L7 Routing:** Correct route matching for `/auth`, `/api`, `/static`, and `/`.
- **Failover:** Traffic avoided unhealthy or disabled backends.
- **Rate Limiting:** Excess requests returned `429`.
- **Admin Control:** Runtime settings changed without restarting the system.
- **Observability:** Alerts, logs, and counters updated correctly.
- **AI Insight:** Summary and anomaly outputs were generated successfully.

These findings validate the proposed architecture and show that the platform is substantial enough for an advanced academic demonstration.

---

# CHAPTER 6: CONCLUSION AND FUTURE SCOPE

## 6.1 Summary of Findings

This project successfully demonstrates the design and implementation of a custom traffic management platform using Python. The final system integrates multiple backend services, a Layer-4 load balancer, a Layer-7 reverse proxy, health-aware routing, multiple balancing strategies, request rate limiting, persistent metrics, realtime monitoring, alerting, admin controls, and an AI-assisted operations layer. The implementation proves that a meaningful multi-component platform can be built in an educational setting without depending entirely on large external frameworks.

One of the major strengths of the project is that it connects theory to practice. Concepts from computer networks, distributed systems, concurrency, database management, software engineering, DevOps, and applied AI are all represented in a concrete working system. Instead of presenting load balancing as an isolated topic, the project shows how routing, observability, resilience, persistence, and operations fit together.

The project is also suitable for final-year presentation because it has clear visual behavior. Traffic can be routed live, backends can be disabled, failover can be shown instantly, strategies can be changed during runtime, alerts can be displayed, and AI-generated summaries can be demonstrated in a simple and understandable way.

## 6.2 Scope for Future Work

Although the platform is already broad and functional, future versions can extend it further in the following directions:

- Role-based access control with multiple admin and viewer accounts
- JWT validation, API-key policies, and request-authentication features
- HTTPS and TLS termination for secure traffic handling
- Dynamic route configuration through structured config files or a database
- Service discovery and auto-scaling simulation
- Prometheus, Grafana, or other production-grade observability integrations
- Kubernetes or cloud deployment support
- Predictive traffic forecasting using historical metrics
- More advanced anomaly detection using trained machine-learning models
- Chaos testing, canary routing, and blue-green deployment simulation

These improvements would take the project from a strong educational prototype toward a more production-oriented intelligent traffic-management platform.

---

# BIBLIOGRAPHY

1. Python Software Foundation. *socket - Low-level networking interface*. Python 3 documentation.
2. Python Software Foundation. *threading - Thread-based parallelism*. Python 3 documentation.
3. Python Software Foundation. *http.server - HTTP servers*. Python 3 documentation.
4. Python Software Foundation. *sqlite3 - DB-API 2.0 interface for SQLite databases*. Python 3 documentation.
5. Fielding, R., Nottingham, M., and Reschke, J. *HTTP Semantics (RFC 9110)*. Internet Engineering Task Force.
6. NGINX Documentation. *HTTP Load Balancing*.
7. HAProxy Technologies. *HAProxy Configuration and Load Balancing Concepts*.
8. Docker Documentation. *Docker Compose Overview*.
9. Tanenbaum, A. S., and Wetherall, D. J. *Computer Networks*. Pearson.
10. Coulouris, G., Dollimore, J., Kindberg, T., and Blair, G. *Distributed Systems: Concepts and Design*. Pearson.
11. OpenAI Platform Documentation. *Responses API and model integration concepts*.

---

## Note

Replace all bracketed placeholders before final submission. Add signature blocks, college logo, page numbers, and any required certificate formatting in Word according to your institution's template. If your department requires screenshots, you can insert dashboard, presentation-view, and routing-demo screenshots after Chapter 5.
