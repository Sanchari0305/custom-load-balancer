import socket
import threading

# Routing table based on URL path
ROUTES = {
    "/api": ("localhost", 9001),
    "/static": ("localhost", 9002),
}

def handle_client(client_socket):
    request = client_socket.recv(4096)
    request_text = request.decode()

    # Extract HTTP path
    try:
        path = request_text.split(" ")[1]
    except IndexError:
        client_socket.close()
        return

    print(f"Incoming request for {path}")

    # Decide backend
    backend = ROUTES.get(path, ("localhost", 9001))

    backend_socket = socket.socket()
    backend_socket.connect(backend)

    # Forward request to backend
    backend_socket.send(request)

    # Get response from backend
    response = backend_socket.recv(4096)

    # Send response back to client
    client_socket.send(response)

    backend_socket.close()
    client_socket.close()

# Start L7 proxy
proxy = socket.socket()
proxy.bind(("localhost", 8080))
proxy.listen()

print("L7 Load Balancer (Reverse Proxy) running on port 8080")

while True:
    client, addr = proxy.accept()
    threading.Thread(target=handle_client, args=(client,)).start()
