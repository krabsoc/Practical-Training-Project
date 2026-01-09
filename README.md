# Gov-Enterprise Intelligence Dashboard

An AI-powered data acquisition and analytics platform for government/enterprise scenarios.
It includes crawler management, deep collection, AI model management, AI analysis reports,
and a visualization big screen with a 3D interactive globe.

## Features
- Dashboard with real-time stats, trends, and resource monitoring.
- AI model management with connection testing and parameter editing.
- Data collection management and deep collection workflow.
- Deep collection management: list, edit, delete, batch operations, and reports.
- AI analysis reports with multi-session chat and database persistence.
- Visualization big screen for unified situational awareness.

## Tech Stack
- Backend: Flask
- Database: SQLite
- Frontend: HTML/CSS/JS, ECharts, Three.js (3D globe)
- AI integration: OpenAI-compatible API

## Project Structure
- `ai-web-app/` Flask application (routes, templates, static assets).
- `app/` local resources and extensions.
- `dist/` design assets and vendor archives.

## Quick Start (Windows)
1) Create and activate a virtual environment:
```bash
python -m venv venv
venv\Scripts\activate
```

2) Install dependencies:
```bash
pip install -r ai-web-app/requirements.txt
```

3) Configure database path:
- Edit `ai-web-app/app/config.py` and set `DATABASE_PATH` to a valid SQLite file path.

4) Run the server:
```bash
python ai-web-app/run.py
```

5) Open in browser:
- http://localhost:5000
- Big screen: http://localhost:5000/big-screen

## Notes
- The app initializes database tables on startup.
- Deep collection can use Crawl4AI if available; otherwise it falls back to basic fetch.
- Static vendor files live under `ai-web-app/app/static/vendor/`.

## License
Private / internal use.
