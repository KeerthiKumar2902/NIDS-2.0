import subprocess
import datetime
import os

QUARANTINE_FILE = "quarantined_ips.csv"

def init_quarantine_file():
    """Creates the CSV file with headers if it doesn't exist."""
    if not os.path.exists(QUARANTINE_FILE):
        with open(QUARANTINE_FILE, "w") as f:
            f.write("Timestamp,IP_Address,Attack_Type,Action\n")

def block_ip(ip_address):
    """Executes the Windows Firewall command to drop all traffic from the IP."""
    print(f"\n[🛡️] NIPS TRIGGERED: Attempting to block {ip_address}...")
    
    # Format the rule name so we can easily find/delete it later
    rule_name = f"NIPS_BLOCK_{ip_address}"
    block_cmd = f'netsh advfirewall firewall add rule name="{rule_name}" dir=in action=block remoteip={ip_address}'
    
    try:
        # Execute silently. check=True raises an error if it fails (e.g., no Admin rights)
        subprocess.run(block_cmd, shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"[✅] SUCCESS: {ip_address} has been blocked at the Gateway Firewall.")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[❌] FAILED TO BLOCK: You MUST run this script as Administrator!")
        return False

def log_to_quarantine(ip_address, attack_type):
    """Logs the incident to the SOC Quarantine CSV."""
    init_quarantine_file()
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(QUARANTINE_FILE, "a") as f:
        f.write(f"{timestamp},{ip_address},{attack_type},Blocked at Gateway\n")
    print(f"[*] Logged incident to {QUARANTINE_FILE}")