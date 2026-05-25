import subprocess
import sys

pipeline = [
    "inbox_engagement_sync.py",
    "review_queue.py",
    "send_outreach.py",
    "post_send_update.py"
]

print("\n======================================")
print("LINKEDIN AUTOMATION PIPELINE START")
print("======================================\n")

for script in pipeline:


    print(f"\nRUNNING: {script}")
    print("--------------------------------------")

    result = subprocess.run(
        [sys.executable, script],
        capture_output=False
    )

    if result.returncode != 0:
        print(f"\n❌ FAILED AT: {script}")
        break

print("\nPIPELINE COMPLETE")