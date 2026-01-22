import socket
import threading

def start_backend(port, name):
    server = socket.socket()
    server.bind(("localhost", port))
    server.listen()
    print(f"{name} running on port {port}")

    while True:
        client, address = server.accept()
        print(f"{name} received connection from {address}")

        client.recv(1024)

        response_body = f"Hello from {name}"
        response = (
            "HTTP/1.1 200 OK\r\n"
            "Content-Type: text/plain\r\n"
            f"Content-Length: {len(response_body)}\r\n"
            "\r\n"
            f"{response_body}"
        ).encode()

        client.send(response)
        client.close()

# Start two backend servers
threading.Thread(target=start_backend, args=(9001, "Backend-1")).start()
threading.Thread(target=start_backend, args=(9002, "Backend-2")).start()
