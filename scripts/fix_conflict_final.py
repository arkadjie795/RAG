with open('chatbot/rag_feeder.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find and fix the conflict
in_conflict = False
output_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    if '<<<<<<< Updated upstream' in line:
        in_conflict = True
        i += 1
        continue
    elif '=======' in line and in_conflict:
        # Skip the first option (upstream)
        while i < len(lines) and '>>>>>>> Stashed changes' not in lines[i]:
            i += 1
        i += 1  # skip the >>>>>>> line
        in_conflict = False
        continue
    elif '>>>>>>> Stashed changes' in line and in_conflict:
        in_conflict = False
        i += 1
        continue
    
    if not in_conflict:
        output_lines.append(line)
    i += 1

with open('chatbot/rag_feeder.py', 'w', encoding='utf-8') as f:
    f.writelines(output_lines)

print('All conflicts resolved')