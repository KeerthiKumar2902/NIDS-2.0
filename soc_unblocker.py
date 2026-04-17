import os
import csv
import subprocess

QUARANTINE_FILE = "quarantined_ips.csv"

def unblock_ip(ip_address):
    """Executes the Windows Firewall command to delete the block rule."""
    rule_name = f"NIPS_BLOCK_{ip_address}"
    # The command to delete a specific rule by name
    unblock_cmd = f'netsh advfirewall firewall delete rule name="{rule_name}"'
    
    try:
        # Run silently. Raises exception if no admin rights or rule doesn't exist
        subprocess.run(unblock_cmd, shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except subprocess.CalledProcessError:
        return False

def process_quarantine():
    print("\n--- 🛡️ SOC INCIDENT REMEDIATION TOOL ---")
    
    if not os.path.exists(QUARANTINE_FILE):
        print("[✓] No quarantine file found. System is clean.")
        return

    # Read the CSV file safely
    with open(QUARANTINE_FILE, "r") as f:
        reader = csv.reader(f)
        rows = list(reader)

    # Check if file only has the header (or is totally empty)
    if len(rows) <= 1:
        print("[✓] No IPs currently in quarantine. System is clean.")
        return

    # Skip the header row
    header = rows[0]
    incidents = rows[1:]
    
    print(f"[*] Found {len(incidents)} incident(s) in quarantine log.\n")
    success_count = 0
    
    for incident in incidents:
        # Ensure row is formatted correctly before unpacking
        if len(incident) >= 3:
            timestamp = incident[0]
            ip_address = incident[1]
            attack_type = incident[2]
            
            print(f"[*] Processing Release for: {ip_address}")
            print(f"    Reason for block: {attack_type} at {timestamp}")
            
            if unblock_ip(ip_address):
                print(f"    -> [✅] SUCCESS: Firewall rule deleted. {ip_address} is unblocked!")
                success_count += 1
            else:
                print(f"    -> [❌] FAILED: Could not unblock {ip_address}. (Did you run as Administrator?)")
    
    # If we successfully unblocked the IPs, wipe the CSV to reset the system
    if success_count > 0:
        print("\n[*] Erasing quarantine logs and resetting system...")
        with open(QUARANTINE_FILE, "w", newline='') as f:
            writer = csv.writer(f)
            writer.writerow(header) # Write the header back
        print("[✓] Quarantine log cleared. Network restored to nominal state.")

if __name__ == "__main__":
    process_quarantine()