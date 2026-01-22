🔹 Custom L4 / L7 Load Balancer (From Scratch)
📌 Overview

This project implements a custom Layer-4 (TCP) and Layer-7 (HTTP) load balancer using Python sockets to understand how real-world networking and distributed systems operate internally.

🧠 Key Concepts

TCP socket programming

Client–server architecture

Round-robin load balancing

HTTP reverse proxy

Path-based routing

🏗️ Architecture
Client
  │
  ▼
L4 Load Balancer (Port 8000)
  │
  ├── Backend-1 (9001)
  └── Backend-2 (9002)

Client
  │
  ▼
L7 Load Balancer (Port 8080)
  │
  ├── /api     → Backend-1
  └── /static  → Backend-2

⚙️ How to Run
# Start backend servers
python backends.py

# Start L4 Load Balancer
python l4_lb.py

# Start L7 Load Balancer
python L7_proxy.py

🧪 Testing
Invoke-WebRequest http://localhost:8000 -UseBasicParsing
Invoke-WebRequest http://localhost:8080/api -UseBasicParsing
Invoke-WebRequest http://localhost:8080/static -UseBasicParsing

🎯 Learnings

Difference between L4 and L7 load balancing

How HTTP works over TCP

How reverse proxies route traffic

Handling concurrency and sockets

🚀 Future Enhancements

Health checks

TLS termination

Rate limiting

Metrics dashboard