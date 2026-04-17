import pandas as pd
import numpy as np
import joblib
import time
import requests
import warnings
import sys
import os
from collections import Counter
from scapy.all import sniff, IP, TCP, UDP, conf, get_if_list

# [NEW] Import our custom prevention module
import nips_prevention 

warnings.filterwarnings("ignore")

# --- CONFIGURATION ---
MODEL_FILE = "models/xgboost_model.pkl" 
LABEL_ENCODER_FILE = "models/label_encoder.pkl"

HOTSPOT_GATEWAY_IP = "192.168.137.1" 
TARGET_IP = "192.168.137.222" 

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
except FileNotFoundError:
    print(f"ERROR: Could not find model files.")
    sys.exit()

# --- FIREBASE FUNCTIONS ---
# [UPDATED] Schema now supports Attacker IP and Action Taken
def update_live_status(status, attack_type, color, attacker_ip="None", action_taken="None"):
    url = f"{FIREBASE_HOST}/security.json?auth={FIREBASE_AUTH}"
    data = {
        "timestamp": int(time.time()),
        "status": status,             # "SECURE" or "DANGER"
        "active_threat": attack_type, # "Normal", "DoS", etc.
        "ui_color": color,            # "green", "red", "orange"
        "attacker_ip": attacker_ip,
        "action_taken": action_taken
    }
    try:
        requests.put(url, json=data) 
    except Exception as e:
        pass 

def send_alert_to_firebase(attack_type, flow_count):
    url = f"{FIREBASE_HOST}/alerts.json?auth={FIREBASE_AUTH}"
    data = {
        "timestamp": int(time.time()),
        "type": attack_type,
        "message": f"Critical {attack_type} detected! (Flows: {flow_count})",
        "severity": "HIGH"
    }
    try:
        requests.post(url, json=data) 
    except Exception as e:
        pass

# [UPDATED] Now returns the External IP addresses alongside the features
def extract_features_from_live_packets(packets):
    if len(packets) == 0: return None, None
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
                flows[flow_id] = {'times': [], 'lens': [], 'syn': 0, 'ack': 0, 'rst': 0, 'psh': 0}
            
            flows[flow_id]['times'].append(timestamp)
            flows[flow_id]['lens'].append(length)
            if 'S' in flags: flows[flow_id]['syn'] += 1
            if 'A' in flags: flows[flow_id]['ack'] += 1
            if 'R' in flags: flows[flow_id]['rst'] += 1
            if 'P' in flags: flows[flow_id]['psh'] += 1

    if not flows: return None, None

    features_list = []
    ip_list = [] # Track the external IP for each flow
    
    for fid, stats in flows.items():
        # Identify the external IP (not our ESP8266)
        external_ip = fid[1] if fid[0] == TARGET_IP else fid[0]
        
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
        ip_list.append(external_ip)
        
    return features_list, ip_list

# --- MAIN LOOP ---
print("\n--- STARTING LIVE NIPS ENGINE (ACTIVE QUARANTINE MODE) ---")
print(f"Targeting ESP IP: {TARGET_IP}")
update_live_status("SECURE", "Normal", "green")

while True:
    try:
        pkts = sniff(iface=INTERFACE, timeout=3)
        
        if len(pkts) < 2:
            print(".", end="", flush=True)
            continue
            
        live_data, external_ips = extract_features_from_live_packets(pkts)
        current_status = "SECURE" 

        if live_data and len(live_data) > 0:
            preds_encoded = model.predict(live_data)
            preds_decoded = le.inverse_transform(preds_encoded)
            probs = model.predict_proba(live_data)
            
            attack_counts = {}
            malicious_ips = [] # Store IPs flagged as dangerous
            
            for i, label in enumerate(preds_decoded):
                confidence = max(probs[i])
                if label != "Normal" and confidence > 0.60:
                    attack_counts[label] = attack_counts.get(label, 0) + 1
                    malicious_ips.append(external_ips[i])
            
            if attack_counts:
                top_attack = max(attack_counts, key=attack_counts.get)
                count = attack_counts[top_attack]
                is_real_attack = False
                
                if top_attack == "DoS" and count > DOS_THRESHOLD: is_real_attack = True
                elif top_attack == "Scanning" and count > SCAN_THRESHOLD: is_real_attack = True
                elif top_attack == "MITM" and count > MITM_THRESHOLD: is_real_attack = True
                
                if is_real_attack:
                    # Find the most frequent attacker IP in this 3-second window
                    primary_attacker_ip = Counter(malicious_ips).most_common(1)[0][0]
                    
                    print(f"\n[!!!] ALERT: {top_attack} Detected! (Flows: {count}) | Source: {primary_attacker_ip}")
                    current_status = "DANGER"
                    
                    # [NIPS LOGIC]
                    if top_attack == "MITM":
                        # Detection Only for Layer 2 Attacks
                        update_live_status("DANGER", top_attack, "red", primary_attacker_ip, "Detected Only (Layer 2)")
                    else:
                        # Active Prevention for Layer 3/4 Attacks
                        success = nips_prevention.block_ip(primary_attacker_ip)
                        if success:
                            nips_prevention.log_to_quarantine(primary_attacker_ip, top_attack)
                            update_live_status("DANGER", top_attack, "red", primary_attacker_ip, "Blocked at Gateway")
                        else:
                            update_live_status("DANGER", top_attack, "red", primary_attacker_ip, "Block Failed (Check Admin Privileges)")
                            
                    send_alert_to_firebase(top_attack, count)
                else:
                    print(f"\n[OK] System Secure (Filtered {count} flows of '{top_attack}')")
            else:
                print(f"\n[OK] Normal Traffic")
        else:
            print(".", end="", flush=True)

        if current_status == "SECURE":
             update_live_status("SECURE", "None", "green")
                
    except KeyboardInterrupt:
        print("\nStopping NIPS...")
        break
    except Exception as e:
        print(f"Error: {e}")