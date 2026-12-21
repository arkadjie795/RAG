# Deployment and Operations

## Application Startup

### Development (Windows)
```
.\run_dashboard.bat
```
Starts uvicorn on 8000, Vite on 5173, opens browser.

### Production (Docker)
```
docker compose up -d --build
# Or: ./deploy.sh
```

## Docker Architecture

### Multi-Stage Build (Dockerfile)
- Stage 1: Node 20 Alpine builds Vue 3 frontend
- Stage 2: Python 3.11-slim with torch CPU, copies frontend dist
- Single-port serving: FastAPI serves SPA on /
- Healthcheck: curl /api/health

### Docker Compose (docker-compose.yml)
- Service: rag3321-app
- Port mapping: ${APP_PORT:-8001}:8000
- Volumes: data_publikasi, database, logs, hf_cache
- Environment: all DB, LLM, SIPETRA configs from .env

## Environment Configuration

### Required .env Variables
| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| DB_CONNECTION | Yes | pgsql | pgsql or empty for local fallback |
| DB_HOST | Yes | 10.133.21.24 | PostgreSQL host |
| DB_PORT | Yes | 5433 | PostgreSQL port |
| DB_DATABASE | Yes | bps_rag3321 | Database name |
| DB_USERNAME | Yes | bpsdemak | DB user |
| DB_PASSWORD | Yes | demak3321 | DB password |
| LLM_PROVIDER | No | gemini | gemini, openai, groq, ollama, mock |
| GEMINI_API_KEY | If gemini | - | Google AI Studio key |
| SIPETRA_CLIENT_ID | If SSO | - | SIPETRA OAuth2 client ID |
| ADMIN_JWT_SECRET | Yes | supersecret_jwt_bps_demak_3321 | Admin token signing |
| APP_PORT | No | 8001 | External port mapping |

### Optional Tuning
| Variable | Default | Description |
|----------|---------|-------------|
| TOP_K_CHUNKS | 4 | Retrieval top-K |
| HYBRID_EF_SEARCH | 300 | HNSW ef_search |
| HYBRID_CANDIDATE_LIMIT | 50 | Hybrid candidate limit |

## Dependencies

### System (Host)
- Docker 24+ with Compose v2
- Git (for deploy.sh)
- VPN/FortiClient (for PostgreSQL at 10.133.21.24:5433)

### Python (container)
fastapi>=0.110.0, uvicorn[standard]>=0.28.0, psycopg2-binary>=2.9.9, pgvector>=0.2.5
sentence-transformers>=2.5.1, torch>=2.2.0 (CPU via pytorch.org/whl/cpu)
chromadb>=0.4.24, pdfplumber>=0.10.4, httpx>=0.27.0, loguru>=0.7.2

### Node.js (build only)
- Node 20 Alpine
- npm ci then npm run build (Vite + Vue 3 + Tailwind)

## Database Setup

### PostgreSQL Provisioning
```sql
CREATE DATABASE bps_rag3321;
CREATE USER bpsdemak WITH ENCRYPTED PASSWORD 'demak3321';
GRANT ALL PRIVILEGES ON DATABASE bps_rag3321 TO bpsdemak;
\c bps_rag3321
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

### Schema Initialization
Auto-created on first run via registry.py, postgres_store.py, create_chat_tables.py

### Index Management
```bash
python scripts/ensure_vector_indexes.py
# Exit code: 0 = success, 1 = failure
```

## External Services
| Service | Purpose | Configuration |
|---------|---------|---------------|
| BPS Web API | Publication catalog, tables | BPS_API_KEY, BPS_API_BASE_URL=https://webapi.bps.go.id/v1/api/, BPS_DOMAIN_ID=3321 |
| SIPETRA SSO | Admin OAuth2 | SIPETRA_CLIENT_ID, SIPETRA_CLIENT_SECRET, SIPETRA_BASE_URL=https://bpsdemak.com |
| Google Gemini | Primary LLM | GEMINI_API_KEY, GEMINI_MODEL=gemini-3.1-flash-lite |
| OpenAI | Fallback LLM | OPENAI_API_KEY, OPENAI_MODEL=gpt-4o-mini |
| Groq | Fallback LLM | GROQ_API_KEY, GROQ_MODEL=llama-3.3-70b-versatile |
| Ollama | Local LLM | OLLAMA_BASE_URL=http://localhost:11434 |
| HuggingFace Hub | Model downloads | HF_HOME via Docker volume hf_cache |

## Runtime Assumptions
| Assumption | Reality | Mitigation |
|------------|---------|------------|
| PostgreSQL at DB_HOST:DB_PORT | Requires VPN/FortiClient | Document in deployment guide |
| BPS Web API accessible | Requires internet + valid API key | Mock mode for offline dev |
| HuggingFace Hub reachable | Model download on first run | Docker volume hf_cache persists |
| Sufficient disk space | 586 PDFs (~2.7GB) + DB + embeddings | Monitor df -h |
| Sufficient RAM | PyTorch + embedding cache + ChromaDB | 8GB+ recommended |
| Timezone | Asia/Jakarta (WIB) | Set in Dockerfile + compose |

## Operational Procedures

### Health Checks
```bash
curl http://localhost:8000/api/health
curl http://localhost:8000/api/system/health
curl http://localhost:8000/api/system/vector-stats
```

### Logs
```bash
docker logs -f rag3321-web
ls logs/
curl http://localhost:8000/api/system/logs?lines=100
```

### Backup
```bash
pg_dump -h 10.133.21.24 -p 5433 -U bpsdemak -d bps_rag3321 > backup_$(date +%F).sql
tar -czf backup_volumes_$(date +%F).tar.gz data_publikasi/ database/ logs/
```

## Known Limitations
1. Single-container - No horizontal scaling without session affinity (in-memory _ACTIVE_SESSIONS)
2. VPN required - PostgreSQL at private IP 10.133.21.24
3. No secrets manager - .env file on host
4. No CI/CD pipeline - Manual deploy.sh only
5. Healthcheck depends on curl - Fails if network partition
6. HF cache volume - Persists across rebuilds but not shared across hosts