# Deployment & Startup Guide – TrafficIQ

## Option 1: Docker Compose Deployment (PostgreSQL 16 + PostGIS 3.4 + Redis + FastAPI + Nginx)
1. Copy `.env.example` to `.env` and set a secure `JWT_SECRET_KEY` (and optional `TOMTOM_API_KEY`).
2. Build and start all services:
   ```bash
   docker compose up --build -d
   ```
3. Run database migrations (optional, tables also initialize on startup):
   ```bash
   docker compose exec backend alembic -c backend/alembic.ini upgrade head
   ```
4. Access the web application:
   - Frontend Command Center: `http://localhost:3000`
   - FastAPI OpenAPI Docs: `http://localhost:8000/api/docs`

## Option 2: Local Development Startup (Windows / Python 3.13 + Node 24)
When Docker/PostgreSQL is not installed locally, TrafficIQ automatically runs with the SQLite + Shapely spatial runtime (`data/trafficiq_local.db`):

1. **Bootstrap Bengaluru OSM, Kaggle Traffic Pulse, Open-Meteo & ML Models**:
   ```powershell
   $env:PYTHONPATH="backend"
   .\.venv\Scripts\python.exe -m app.bootstrap
   ```
2. **Start FastAPI Backend**:
   ```powershell
   $env:PYTHONPATH="backend"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Start React Frontend**:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
4. Open `http://localhost:5173` in a browser.
