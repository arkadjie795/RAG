import subprocess
import sys

for i in range(5):
    result = subprocess.run([
        sys.executable, 'scripts/maintain_official_links.py', 
        '--skip-api', '--validate-only', '--sample-size', '10'
    ], capture_output=True, text=True, timeout=90)
    print(f'Batch {i+1} done')
    if 'Valid:' in result.stdout:
        for line in result.stdout.split('\n'):
            if 'Valid:' in line or 'Invalid:' in line:
                print(f'  {line.strip()}')
    if result.stderr:
        print(f'  Error: {result.stderr[:200]}')

print("All batches done")