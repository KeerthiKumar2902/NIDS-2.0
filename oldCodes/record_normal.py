import time
import sys
from scapy.all import sniff, IP, wrpcap, conf

# --- CONFIGURATION ---
TARGET_PACKET_COUNT = 20000  # Stop after capturing this many packets
OUTPUT_FILE = "normal.pcap"
HOTSPOT_GATEWAY_IP = "192.168.137.1"
TARGET_IP = "192.168.137.234" # <--- VERIFY YOUR ESP IP!

# --- AUTO-DETECT INTERFACE ---
print(f"Searching for adapter with IP: {HOTSPOT_GATEWAY_IP}...")
INTERFACE = None
for iface in conf.ifaces.values():
    if iface.ip == HOTSPOT_GATEWAY_IP:
        INTERFACE = iface
        print(f" -> FOUND: {iface.name}")
        break

if INTERFACE is None:
    # Fallback search by name
    for iface in conf.ifaces.values():
        if "Local Area Connection* 10" in iface.name or "Microsoft Wi-Fi Direct" in iface.description:
            INTERFACE = iface
            print(f" -> Fallback Match: {iface.name}")
            break

if INTERFACE is None:
    print("[ERROR] Could not find Hotspot. Check IP or Name.")
    sys.exit()

# --- CAPTURE FUNCTION ---
packets_list = []

def packet_handler(pkt):
    global packets_list
    
    if IP in pkt:
        # Check if the packet is coming FROM or going TO the ESP
        if pkt[IP].src == TARGET_IP or pkt[IP].dst == TARGET_IP:
            packets_list.append(pkt)
            
            # Progress Display
            count = len(packets_list)
            percent = (count / TARGET_PACKET_COUNT) * 100
            print(f"Captured: {count} / {TARGET_PACKET_COUNT} ({percent:.1f}%)", end="\r")
            
            # STOP COMMAND
            if count >= TARGET_PACKET_COUNT:
                return True # This tells Scapy to stop sniffing

print(f"\n--- RECORDING NORMAL TRAFFIC ---")
print(f"Target: {TARGET_PACKET_COUNT} packets from {TARGET_IP}")
print("1. Leave the ESP running.")
print("2. Occasionally breathe on the sensor to create data variations.")
print("3. Sit back and wait (This might take 15-30 mins depending on ESP speed).")
print("-----------------------------------------------------------------")

try:
    # 'stop_filter' checks every packet. If it returns True, sniff stops.
    # We create a lambda function that checks our list size.
    sniff(iface=INTERFACE, prn=packet_handler, stop_filter=lambda x: len(packets_list) >= TARGET_PACKET_COUNT)
    
    print(f"\n\nTarget Reached! Saving {len(packets_list)} packets...")
    wrpcap(OUTPUT_FILE, packets_list)
    print(f"SUCCESS! Saved to {OUTPUT_FILE}")

except KeyboardInterrupt:
    print(f"\n\nStopped manually. Saving {len(packets_list)} packets...")
    wrpcap(OUTPUT_FILE, packets_list)
    print(f"SUCCESS! Saved to {OUTPUT_FILE}")