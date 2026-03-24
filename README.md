# Hestia Voice AI Workshop

A real-time voice AI agent workshop using LiveKit, Next.js, PostgreSQL, and Weaviate.

## Quick Start

```bash
# Start all services (PostgreSQL, Adminer, Next.js, Weaviate)
docker compose up --build -d

# View logs
docker compose logs -f voice-platform

# Stop services
docker compose down
```

## Services

- **Next.js App:** `http://localhost:3000` — Main workshop application
- **Adminer:** `http://localhost:8081` — Database admin UI
- **PostgreSQL:** `localhost:5432` — Database
- **Weaviate:** `http://localhost:8080` — Vector database for FAQ RAG

## Directory Structure

```
hestia-voice-ai/
├── docker-compose.yml       # Docker orchestration
├── data/                    # FAQ data and ingestion
│   ├── faq.jsonl            # FAQ entries (question + answer)
│   ├── ingest.py            # Ingestion script
│   └── requirements.txt     # Python deps for ingestion
├── voice-platform/          # Next.js app (API + frontend)
│   ├── app/api/            # API routes
│   ├── lib/                # Prisma client singleton
│   ├── prisma/             # Database schema
│   └── start.sh            # Container startup script
└── worker/                 # LiveKit worker (Python)
    ├── rag_tool.py          # Weaviate RAG tool for FAQ search
    └── tools.py             # Agent function tools
```

## FAQ Ingestion

The `data/` directory contains FAQ entries for the Hestia '26 fest. Run the ingestion script to embed and store them in Weaviate using the `sentence-transformers/all-MiniLM-L6-v2` model.

### Prerequisites

Make sure Weaviate is running:

```bash
docker compose up -d weaviate
```

### Option 1 — Run locally

```bash
cd data
python ingest.py
```

By default connects to `localhost:8080`. Override if needed:

```bash
WEAVIATE_HOST=localhost WEAVIATE_HTTP_PORT=8080 WEAVIATE_GRPC_PORT=50051 python ingest.py
```

### Option 2 — Run via Docker (recommended)

The `ingest` service in `docker-compose.yml` mounts `data/`, installs dependencies, and connects to the `weaviate` container automatically. It only runs when explicitly invoked (it is excluded from `docker compose up` via a profile).

```bash
# Ensure Weaviate is running first
docker compose up -d weaviate

# Run the ingest container (exits automatically when done)
docker compose --profile ingest run --rm ingest
```

Re-running the script will **drop and recreate** the `FAQ` collection, so it is safe to run multiple times after updating `faq.jsonl`.

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/session` | POST | Create a new session |
| `/api/session/end` | POST | End a session |
| `/api/session/[id]` | GET | Fetch session + events + scores |
| `/api/event` | POST | Log an event |
| `/api/score` | POST | Add score + update session total |

## Database Schema

- **Session:** Voice AI session tracking
- **Event:** Session events (speech, responses, etc.)
- **Score:** Session scoring with reasons

## Development

### Voice Platform (Next.js)

```bash
cd voice-platform
npm install
npx prisma generate
npm run dev
```

### Worker (LiveKit)

```bash
cd worker
# Setup coming soon
```

## Notes

- Database schema uses no foreign keys (workshop-friendly)
- Prisma client is generated automatically in Docker
- Source code is volume-mounted for hot-reload
- Adminer available at `http://localhost:8081` for data inspection
