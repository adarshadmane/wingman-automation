# test_server.py
import socket

with socket.socket() as s:
    s.bind(('0.0.0.0', 7001))
    s.listen()
    print("Test server listening...")
    conn, addr = s.accept()
    print("Client connected:", addr)
    while True:
        data = conn.recv(4096)
        if not data:
            break
        print("Received:", data[:100])  # Print first 100 bytes
        conn.sendall(data)  # Echo back