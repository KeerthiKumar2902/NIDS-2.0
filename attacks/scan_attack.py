import socket
import time
import sys
from datetime import datetime

# --- CONFIGURATION ---
TARGET_IP = "192.168.137.215"  # <--- YOUR ESP IP
START_PORT = 1
END_PORT = 200            # Scan top 200 ports

print(f"--- STARTING PORT SCANNING ATTACK ON {TARGET_IP} ---")
print(f"Targeting Ports {START_PORT} to {END_PORT}")
print("Press Ctrl+C to stop...")

try:
    # Loop through ports rapidly
    for port in range(START_PORT, END_PORT + 1):
        try:
            # 1. Create a socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.05) # Very fast timeout (0.05s)
            
            # 2. Try to connect (The "Knock")
            result = sock.connect_ex((TARGET_IP, port))
            
            # 3. Print status (Open/Closed)
            if result == 0:
                print(f" -> Port {port}: OPEN")
            else:
                # We don't print closed ports to keep terminal clean, 
                # but the NIDS sees the attempt!
                pass
                
            sock.close()
            
            # 4. Small delay to ensure NIDS captures it as a stream
            time.sleep(0.02)
            
            # Progress indicator
            if port % 10 == 0:
                print(f"Scanned {port} ports...", end="\r")

        except KeyboardInterrupt:
            break
        except Exception:
            pass

    print("\n\nScan Complete. Repeating for continuous effect...")
    # Repeat the loop to ensure NIDS catches it
    while True:
        print(" -- RESTARTING SCAN ROUND --")
        for port in range(START_PORT, 50): # Just scan top 50 repeatedly
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.05)
            sock.connect_ex((TARGET_IP, port))
            sock.close()
            time.sleep(0.02)

except KeyboardInterrupt:
    print("\nScan Stopped.")