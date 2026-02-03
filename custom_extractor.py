import pandas as pd
import numpy as np
from scapy.all import rdpcap, IP, TCP, UDP
import os
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore")

def extract_features(pcap_file, label_value, label_name):
    print(f"Processing {pcap_file}...")
    
    try:
        # Read the PCAP file
        # Note: If files are >50MB, this might be slow. 
        # But for your trimmed files (20k packets), it's instant.
        packets = rdpcap(pcap_file)
    except MemoryError:
        print(f"Error: {pcap_file} is too large! Please use the trimmed version.")
        return None
    except Exception as e:
        print(f"Error reading {pcap_file}: {e}")
        return None

    data = []
    
    # Dictionary to store flows
    # Key = (SrcIP, DstIP, SrcPort, DstPort, Proto)
    flows = {}

    print(f" -> Analyzing {len(packets)} packets...")

    for pkt in packets:
        # We only look at IP packets (IPv4)
        if IP in pkt:
            src_ip = pkt[IP].src
            dst_ip = pkt[IP].dst
            proto = pkt[IP].proto
            length = len(pkt)
            time = float(pkt.time)

            sport = 0
            dport = 0
            flags = ""
            
            # Extract Transport Layer Info
            if TCP in pkt:
                sport = pkt[TCP].sport
                dport = pkt[TCP].dport
                flags = str(pkt[TCP].flags) # Capture SYN, ACK, FIN, RST
            elif UDP in pkt:
                sport = pkt[UDP].sport
                dport = pkt[UDP].dport
            else:
                continue # Skip ICMP/Others for now to keep features consistent

            # 5-Tuple Key (The Definition of a "Flow")
            flow_id = (src_ip, dst_ip, sport, dport, proto)
            
            if flow_id not in flows:
                flows[flow_id] = {
                    'timestamps': [],
                    'lengths': [],
                    'syn_count': 0,
                    'ack_count': 0,
                    'fin_count': 0,
                    'rst_count': 0,
                    'psh_count': 0
                }
            
            # Store raw data
            flows[flow_id]['timestamps'].append(time)
            flows[flow_id]['lengths'].append(length)
            
            # Count Flags (Crucial for Scans & DoS)
            if 'S' in flags: flows[flow_id]['syn_count'] += 1
            if 'A' in flags: flows[flow_id]['ack_count'] += 1
            if 'F' in flags: flows[flow_id]['fin_count'] += 1
            if 'R' in flags: flows[flow_id]['rst_count'] += 1
            if 'P' in flags: flows[flow_id]['psh_count'] += 1

    # --- CALCULATE STATISTICAL FEATURES ---
    print(f" -> Calculating features for {len(flows)} flows...")
    
    for flow_id, stats in flows.items():
        timestamps = stats['timestamps']
        lengths = stats['lengths']
        
        # 1. Flow Duration
        duration = max(timestamps) - min(timestamps)
        
        # 2. Flow Rates
        total_packets = len(timestamps)
        total_bytes = sum(lengths)
        
        # Avoid divide by zero
        if duration > 0:
            flow_bytes_s = total_bytes / duration
            flow_packets_s = total_packets / duration
        else:
            flow_bytes_s = 0
            flow_packets_s = 0
        
        # 3. Packet Length Statistics
        max_len = np.max(lengths)
        min_len = np.min(lengths)
        mean_len = np.mean(lengths)
        std_len = np.std(lengths)
        var_len = np.var(lengths)
        
        # 4. Inter-Arrival Time (IAT) Statistics
        # The time gap between consecutive packets
        if len(timestamps) > 1:
            iat = np.diff(sorted(timestamps))
            iat_mean = np.mean(iat)
            iat_std = np.std(iat)
            iat_max = np.max(iat)
            iat_min = np.min(iat)
        else:
            iat_mean = 0
            iat_std = 0
            iat_max = 0
            iat_min = 0

        # 5. Flag Ratios (Helpful to detect SYN Floods)
        syn_ratio = stats['syn_count'] / total_packets
        ack_ratio = stats['ack_count'] / total_packets

        # Append to dataset
        data.append({
            'Flow Duration': duration,
            'Total Fwd Packets': total_packets,
            'Total Length of Fwd Packets': total_bytes,
            'Fwd Packet Length Max': max_len,
            'Fwd Packet Length Min': min_len,
            'Fwd Packet Length Mean': mean_len,
            'Fwd Packet Length Std': std_len,
            'Fwd Packet Length Var': var_len,
            'Flow Bytes/s': flow_bytes_s,
            'Flow Packets/s': flow_packets_s,
            'Flow IAT Mean': iat_mean,
            'Flow IAT Std': iat_std,
            'Flow IAT Max': iat_max,
            'Flow IAT Min': iat_min,
            'Fwd PSH Flags': stats['psh_count'],
            'Fwd RST Flags': stats['rst_count'],   # High in Scans
            'SYN Flag Ratio': syn_ratio,           # High in DoS
            'ACK Flag Ratio': ack_ratio,
            'Label': label_value,
            'Attack_Type': label_name
        })

    return pd.DataFrame(data)

# --- MAIN EXECUTION ---
dfs = []

# List of your files (Ensure names match exactly)
files_to_process = [
    ("normal.pcap", 0, "Normal"),
    ("dos.pcap", 1, "DoS"),
    ("scan.pcap", 1, "Scanning"),
    ("mitm.pcap", 1, "MITM")
]

for filename, label_code, label_name in files_to_process:
    if os.path.exists(filename):
        df = extract_features(filename, label_code, label_name)
        if df is not None:
            dfs.append(df)
    else:
        print(f"Skipping {filename} (File not found in folder)")

# Save Final Dataset
if dfs:
    final_df = pd.concat(dfs, ignore_index=True)
    
    # Fill NaN values with 0 (Safe cleanup)
    final_df = final_df.fillna(0)
    
    final_df.to_csv("final_dataset.csv", index=False)
    print("\nSUCCESS! Saved 'final_dataset.csv'.")
    print("\nClass Distribution:")
    print(final_df['Attack_Type'].value_counts())
else:
    print("No data extracted. Please check file names.")