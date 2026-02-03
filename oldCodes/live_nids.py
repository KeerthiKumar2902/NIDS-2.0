import pandas as pd
import numpy as np
import joblib
import time
import requests
import warnings
import sys
from scapy.all import sniff, IP, TCP, UDP, conf, get_if_list

warnings.filterwarnings("ignore")

# --- CONFIGURATION ---
MODEL_FILE = "nids_model.pkl"
HOTSPOT_GATEWAY_IP = "192.168.137.1" 
TARGET_IP = "192.168.137.223" 

# Firebase Settings
FIREBASE_HOST = "https://iot-ids-monitor-default-rtdb.asia-southeast1.firebasedatabase.app"
FIREBASE_AUTH = "yWcid5IwafKU0GSwqLuHw8gjWcLXDnGWxDDhTzTD" 

# --- THRESHOLDS (The "Noise Filter") ---
# Real attacks create massive traffic. We ignore anything below these numbers.
DOS_THRESHOLD = 10       # Must see >10 flows in 3 seconds to call it DoS
SCAN_THRESHOLD = 5       # Must see >5 flows to call it Scanning

# --- INTERFACE DETECTION ---
print(f"Searching for adapter with IP: {HOTSPOT_GATEWAY_IP}...")
INTERFACE = None
for iface in conf.ifaces.values():
    if iface.ip == HOTSPOT_GATEWAY_IP:
        INTERFACE = iface
        print(f" -> FOUND: {iface.name}")
        break

if INTERFACE is None:
    # Fallback for manual matching if auto-detect fails
    print(f"\n[WARNING] Auto-detect failed. Searching by name...")
    for iface in conf.ifaces.values():
        if "Local Area Connection* 10" in iface.name or "Microsoft Wi-Fi Direct" in iface.description:
            INTERFACE = iface
            print(f" -> Match found: {iface.name}")
            break

if INTERFACE is None:
    print("CRITICAL ERROR: Could not find Hotspot Adapter.")
    sys.exit()

# --- LOAD MODEL ---
print("Loading NIDS Model...")
model = joblib.load(MODEL_FILE)
print("Model Loaded Successfully!")

def send_alert_to_firebase(attack_type):
    url = f"{FIREBASE_HOST}/alerts.json?auth={FIREBASE_AUTH}"
    data = {
        "timestamp": int(time.time()),
        "type": attack_type,
        "message": f"Critical {attack_type} detected on IoT Network!"
    }
    try:
        requests.post(url, json=data)
        print(f" -> Alert sent to Firebase: {attack_type}")
    except Exception as e:
        print(f" -> Firebase Error: {e}")

def extract_features_from_live_packets(packets):
    if len(packets) == 0: return None
    flows = {}
    for pkt in packets:
        if IP in pkt:
            if pkt[IP].src != TARGET_IP and pkt[IP].dst != TARGET_IP: continue 
            
            src, dst = pkt[IP].src, pkt[IP].dst
            length, timestamp = len(pkt), float(pkt.time)
            
            if TCP in pkt: sport, dport = pkt[TCP].sport, pkt[TCP].dport
            elif UDP in pkt: sport, dport = pkt[UDP].sport, pkt[UDP].dport
            else: continue

            flow_id = (src, dst, sport, dport)
            if flow_id not in flows: flows[flow_id] = {'times': [], 'lens': [], 'flags': []}
            
            flows[flow_id]['times'].append(timestamp)
            flows[flow_id]['lens'].append(length)
            if TCP in pkt: flows[flow_id]['flags'].append(str(pkt[TCP].flags))

    if not flows: return None

    features_list = []
    for fid, stats in flows.items():
        times, lens, flags = stats['times'], stats['lens'], stats['flags']
        duration = max(times) - min(times)
        total_pkts = len(times)
        total_bytes = sum(lens)
        
        byte_rate = total_bytes / duration if duration > 0 else 0
        pkt_rate = total_pkts / duration if duration > 0 else 0
        
        mean_len = np.mean(lens)
        max_len, min_len = max(lens), min(lens)
        std_len, var_len = np.std(lens), np.var(lens)
        
        if len(times) > 1:
            iat = np.diff(sorted(times))
            iat_mean, iat_std = np.mean(iat), np.std(iat)
            iat_max, iat_min = np.max(iat), np.min(iat)
        else:
            iat_mean = 0; iat_std = 0; iat_max = 0; iat_min = 0

        syn_count = sum(1 for f in flags if 'S' in f)
        ack_count = sum(1 for f in flags if 'A' in f)
        rst_count = sum(1 for f in flags if 'R' in f)
        psh_count = sum(1 for f in flags if 'P' in f)
        
        syn_ratio = syn_count / total_pkts if total_pkts > 0 else 0
        ack_ratio = ack_count / total_pkts if total_pkts > 0 else 0

        features_list.append([
            duration, total_pkts, total_bytes, max_len, min_len, mean_len, 
            std_len, var_len, byte_rate, pkt_rate, iat_mean, iat_std, 
            iat_max, iat_min, psh_count, rst_count, syn_ratio, ack_ratio
        ])
    return features_list

# --- MAIN LOOP ---
print("\n--- STARTING LIVE NIDS ENGINE (FILTERED) ---")
print(f"Targeting ESP IP: {TARGET_IP}")
print(f"DoS Threshold: >{DOS_THRESHOLD} flows | Scan Threshold: >{SCAN_THRESHOLD} flows")

while True:
    try:
        pkts = sniff(iface=INTERFACE, timeout=3)
        if len(pkts) < 2:
            print(".", end="", flush=True)
            continue
            
        live_data = extract_features_from_live_packets(pkts)
        
        if live_data and len(live_data) > 0:
            predictions = model.predict(live_data)
            probs = model.predict_proba(live_data)
            
            attack_counts = {}
            for i, label in enumerate(predictions):
                confidence = max(probs[i])
                if label != "Normal" and confidence > 0.65:
                    attack_counts[label] = attack_counts.get(label, 0) + 1
            
            if attack_counts:
                top_attack = max(attack_counts, key=attack_counts.get)
                count = attack_counts[top_attack]
                
                # --- INTELLIGENT FILTERING LOGIC ---
                is_real_attack = False
                
                if top_attack == "DoS":
                    if count > DOS_THRESHOLD: is_real_attack = True
                    else: print(f" [Noise] Ignored minor DoS signal ({count} flows)")
                
                elif top_attack == "Scanning":
                    if count > SCAN_THRESHOLD: is_real_attack = True
                    else: print(f" [Noise] Ignored minor Scan signal ({count} flows)")
                
                elif top_attack == "MITM":
                    # Fix: Require at least 2 flows to confirm MITM (kills the random 1-flow noise)
                    if count > 2: is_real_attack = True
                    else: print(f" [Noise] Ignored minor MITM signal ({count} flows)")
                
                if is_real_attack:
                    print(f"\n[!!!] ALERT: {top_attack} Detected! (Severity: High | Flows: {count})")
                    send_alert_to_firebase(top_attack)
            else:
                print(f"\n[OK] Normal Traffic")
        else:
            print(".", end="", flush=True)
                
    except KeyboardInterrupt:
        print("\nStopping NIDS...")
        break
    except Exception as e:
        print(f"Error: {e}")