import socket
import itertools
import threading

# List of backend servers
backends = [("localhost", 9001), ("localhost", 9002)]
backend_cycle = itertools.cycle(backends)

def handle_client(client_socket):
    backend = next(backend_cycle)

    backend_socket = socket.socket()
    backend_socket.connect(backend)

    # Receive request from client
    request = client_socket.recv(4096)

    # Forward request to backend
    backend_socket.send(request)

    # Receive response from backend
    response = backend_socket.recv(4096)

    # Send response back to client
    client_socket.send(response)

    backend_socket.close()
    client_socket.close()

# Start load balancer
lb = socket.socket()
lb.bind(("localhost", 8000))
lb.listen()

print("L4 Load Balancer running on port 8000")

while True:
    client, addr = lb.accept()
    threading.Thread(target=handle_client, args=(client,)).start()
