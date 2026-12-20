import socket, threading, time, http.server, urllib.request, subprocess
srv = http.server.HTTPServer(("127.0.0.1", 8080), http.server.SimpleHTTPRequestHandler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.3)
u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.sendto(b"hello from udp", ("127.0.0.1", 5353))
time.sleep(0.2)
urllib.request.urlopen("http://127.0.0.1:8080/sniffer.py").read()
time.sleep(0.2)
try: subprocess.run(["ping","-c","2","127.0.0.1"],capture_output=True)
except FileNotFoundError: pass
