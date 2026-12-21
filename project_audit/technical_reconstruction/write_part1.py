# -*- coding: utf-8 -*-
import os
BASE = r'C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG\project_audit\technical_reconstruction'
def write(filename, content):
    with open(os.path.join(BASE, filename), 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'Written: {filename}')

content = """# Frontend Reconstruction Guide

## A. Frontend Overview

### A.1 Purpose
The frontend is a Vue 3 Single Page Application (SPA) serving as the user interface for Sahabat Data BPS. It provides two distinct portals: a public chat interface for statistical queries and an admin portal for data ingestion management and data exploration.

### A.2 Scope
- **Public Portal:** Statistical chatbot with streaming SSE responses
- **Admin Portal:** Ingestion control, data exploration, vector observability, audit views
- **Technology:** Vue 3, Vue Router 4, Tailwind CSS, Vite
- **Build Tool:** Vite with proxy to backend API

### A.3 Key Metrics (Verified)

| Metric | Value | Source |
|--------|-------|--------|
| Framework | Vue 3.5.42 | package.json |
| Router | Vue Router 4.6.4 | package.json |
| Styling | Tailwind CSS 3.4.17 | package.json |
| Icons | lucide-vue-next 1.0.0 | package.json |
| Build Tool | Vite 8.3.0 | package.json |
| Node Version | 18+ (implied) | vite.config.js |
| Pages/Views | 8 components | views/ |
| Components | 7+ sub-components | components/ |
"""

with open(os.path.join(BASE, '06_FRONTEND_RECONSTRUCTION.md'), 'w', encoding='utf-8') as f:
    f.write(content)
print('Written: 06_FRONTEND_RECONSTRUCTION.md')