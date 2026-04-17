import socket
import time
import sys

# --- CONFIGURATION ---
TARGET_IP = "192.168.137.117"  
START_PORT = 1
END_PORT = 200

print(f"--- STARTING PORT SCANNING ATTACK ON {TARGET_IP} ---")
print("Press Ctrl+C to stop...")

consecutive_fails = 0 # [NEW] Tracker for firewall blocking

try:
    while True:
        print("\n -- INITIATING SCAN ROUND --")
        for port in range(START_PORT, END_PORT + 1):
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(0.05) 
                result = sock.connect_ex((TARGET_IP, port))
                
                if result == 0:
                    print(f" -> Port {port}: OPEN")
                    consecutive_fails = 0 # Reset tracker if successful
                else:
                    consecutive_fails += 1 # Increment if closed or blocked
                    
                sock.close()
                time.sleep(0.02)
                
                if port % 10 == 0:
                    print(f"Scanned {port} ports...", end="\r")

                # [NEW] If 20 ports timeout consecutively, we've hit the firewall wall
                if consecutive_fails > 20:
                    print("\n\n[-] ERROR: Target Unreachable.")
                    print("[-] FATAL: NIPS detected recon activity and dropped our IP.")
                    print("[-] Scanning tools blinded. Exiting...")
                    sys.exit(0)

            except KeyboardInterrupt:
                raise
            except Exception:
                consecutive_fails += 1

except KeyboardInterrupt:
    print("\nScan Stopped.")