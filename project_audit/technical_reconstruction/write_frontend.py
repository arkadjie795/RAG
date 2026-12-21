# -*- coding: utf-8 -*-
import os
BASE = r'C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG\project_audit\technical_reconstruction'
def write(filename, content):
    with open(os.path.join(BASE, filename), 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'Written: {filename}')
def append(filename, content):
    with open(os.path.join(BASE, filename), 'a', encoding='utf-8') as f:
        f.write(content)
    print(f'Appended: {filename}')