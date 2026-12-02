import os
import subprocess

from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py

# Define the path to the scripts
#script_path = '/Users/shail/Documents/Trading/My-Code/'

# Run web_hourly_to_db.py
web_hourly_script = os.path.join(BASE_DIR, "web_hourly_to_db.py")
#onetimedb_script = f"{BASE_DIR}onetimedb_hrly_shortlist.py"
onetimedb_script = os.path.join(BASE_DIR, "hrly_fno_nonfno_shortlist.py")

try:
    # Run the first script
    subprocess.run(['python3', web_hourly_script], check=True)
    print(f"Successfully ran {web_hourly_script}")

    # Run the second script after the first completes
    subprocess.run(['python3', onetimedb_script], check=True)
    print(f"Successfully ran {onetimedb_script}")

except subprocess.CalledProcessError as e:
    print(f"An error occurred while running the scripts: {e}")
