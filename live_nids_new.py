import pandas as pd
import numpy as np
import joblib
import time
import requests
import warnings
import sys
import os
from scapy.all import sniff, IP, TCP, UDP, conf, get_if_list

warnings.filterwarnings("ignore")

# --- CONFIGURATION ---
MODEL_FILE = "models/xgboost_model.pkl" 
LABEL_ENCODER_FILE = "models/label_encoder.pkl"

HOTSPOT_GATEWAY_IP = "192.168.137.1" 
TARGET_IP = "192.168.137.215" # <--- YOUR IP (Kept this)

# Firebase Settings
FIREBASE_HOST = "https://iot-ids-monitor-default-rtdb.asia-southeast1.firebasedatabase.app"
FIREBASE_AUTH = "yWcid5IwafKU0GSwqLuHw8gjWcLXDnGWxDDhTzTD" 

# --- THRESHOLDS ---
DOS_THRESHOLD = 10       
SCAN_THRESHOLD = 5       
MITM_THRESHOLD = 2       

# --- INTERFACE DETECTION ---
print(f"Searching for adapter with IP: {HOTSPOT_GATEWAY_IP}...")
INTERFACE = None
for iface in conf.ifaces.values():
    if iface.ip == HOTSPOT_GATEWAY_IP:
        INTERFACE = iface
        print(f" -> FOUND: {iface.name}")
        break

if INTERFACE is None:
    print(f"\n[WARNING] Auto-detect failed. Searching by name...")
    for iface in conf.ifaces.values():
        if "Local Area Connection* 10" in iface.name or "Microsoft Wi-Fi Direct" in iface.description:
            INTERFACE = iface
            print(f" -> Match found: {iface.name}")
            break

if INTERFACE is None:
    print("CRITICAL ERROR: Could not find Hotspot Adapter.")
    sys.exit()

# --- LOAD BRAINS ---
print(f"Loading AI Model: {MODEL_FILE}...")
try:
    model = joblib.load(MODEL_FILE)
    le = joblib.load(LABEL_ENCODER_FILE)
    print("Brain Loaded Successfully!")
    print(f"Classes: {le.classes_}")
except FileNotFoundError:
    print(f"ERROR: Could not find model files.")
    sys.exit()

# --- FIREBASE FUNCTIONS ---

# [NEW] Function to update the Live Red/Green Status Banner
def update_live_status(status, attack_type, color):
    url = f"{FIREBASE_HOST}/nids_status.json?auth={FIREBASE_AUTH}"
    data = {
        "timestamp": int(time.time()),
        "system_status": status,      # "SECURE" or "DANGER"
        "attack_type": attack_type,   # "Normal", "DoS", etc.
        "ui_color": color             # "green", "red", "orange"
    }
    try:
        requests.put(url, json=data) # PUT overwrites!
    except Exception as e:
        pass 

# [EXISTING] Function to append to History Table
def send_alert_to_firebase(attack_type, flow_count):
    url = f"{FIREBASE_HOST}/alerts.json?auth={FIREBASE_AUTH}"
    data = {
        "timestamp": int(time.time()),
        "type": attack_type,
        "message": f"Critical {attack_type} detected! (Flows: {flow_count})",
        "severity": "HIGH"
    }
    try:
        requests.post(url, json=data) # POST appends!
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
            
            if TCP in pkt: 
                sport, dport = pkt[TCP].sport, pkt[TCP].dport
                flags = str(pkt[TCP].flags)
            elif UDP in pkt: 
                sport, dport = pkt[UDP].sport, pkt[UDP].dport
                flags = ""
            else: continue

            flow_id = (src, dst, sport, dport)
            if flow_id not in flows: 
                flows[flow_id] = {
                    'times': [], 'lens': [], 
                    'syn': 0, 'ack': 0, 'rst': 0, 'psh': 0
                }
            
            flows[flow_id]['times'].append(timestamp)
            flows[flow_id]['lens'].append(length)
            
            if 'S' in flags: flows[flow_id]['syn'] += 1
            if 'A' in flags: flows[flow_id]['ack'] += 1
            if 'R' in flags: flows[flow_id]['rst'] += 1
            if 'P' in flags: flows[flow_id]['psh'] += 1

    if not flows: return None

    features_list = []
    for fid, stats in flows.items():
        times, lens = stats['times'], stats['lens']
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

        syn_ratio = stats['syn'] / total_pkts if total_pkts > 0 else 0
        ack_ratio = stats['ack'] / total_pkts if total_pkts > 0 else 0

        features_list.append([
            duration, total_pkts, total_bytes, max_len, min_len, mean_len, 
            std_len, var_len, byte_rate, pkt_rate, iat_mean, iat_std, 
            iat_max, iat_min, stats['psh'], stats['rst'], syn_ratio, ack_ratio
        ])
    return features_list

# --- MAIN LOOP ---
print("\n--- STARTING LIVE NIDS ENGINE (PROFESSIONAL MODE) ---")
print(f"Targeting ESP IP: {TARGET_IP}")
print(f"Filters: DoS > {DOS_THRESHOLD} | Scan > {SCAN_THRESHOLD} | MITM > {MITM_THRESHOLD}")

# [NEW] Set Status to Green on Start
update_live_status("SECURE", "Normal", "green")

while True:
    try:
        pkts = sniff(iface=INTERFACE, timeout=3)
        
        if len(pkts) < 2:
            print(".", end="", flush=True)
            continue
            
        live_data = extract_features_from_live_packets(pkts)
        
        # [NEW] Track status for this window
        current_status = "SECURE" 

        if live_data and len(live_data) > 0:
            preds_encoded = model.predict(live_data)
            preds_decoded = le.inverse_transform(preds_encoded)
            probs = model.predict_proba(live_data)
            
            attack_counts = {}
            
            for i, label in enumerate(preds_decoded):
                confidence = max(probs[i])
                if label != "Normal" and confidence > 0.60:
                    attack_counts[label] = attack_counts.get(label, 0) + 1
            
            if attack_counts:
                top_attack = max(attack_counts, key=attack_counts.get)
                count = attack_counts[top_attack]
                
                is_real_attack = False
                
                if top_attack == "DoS":
                    if count > DOS_THRESHOLD: is_real_attack = True
                
                elif top_attack == "Scanning":
                    if count > SCAN_THRESHOLD: is_real_attack = True
                
                elif top_attack == "MITM":
                    if count > MITM_THRESHOLD: is_real_attack = True
                
                if is_real_attack:
                    print(f"\n[!!!] ALERT: {top_attack} Detected! (Severity: High | Flows: {count})")
                    
                    # [NEW] Update Live Status to RED
                    update_live_status("DANGER", top_attack, "red")
                    current_status = "DANGER"
                    
                    # Log to History
                    send_alert_to_firebase(top_attack, count)
                else:
                    print(f"\n[OK] System Secure (Filtered {count} flows of '{top_attack}')")
                    
            else:
                print(f"\n[OK] Normal Traffic")
        else:
            print(".", end="", flush=True)

        # [NEW] If no attack was found in this window, reset to GREEN
        if current_status == "SECURE":
             update_live_status("SECURE", "Normal", "green")
                
    except KeyboardInterrupt:
        print("\nStopping NIDS...")
        break
    except Exception as e:
        print(f"Error: {e}")