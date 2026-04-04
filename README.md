# Spelling Bee Practice App

Self-hosted spelling bee practice and testing app for an Ubuntu LXC home network setup.

## What it includes

- FastAPI backend with SQLite storage
- React frontend built with Vite
- Docker Compose deployment
- Automatic first-boot seeding from `Spelling_Bee_2026_Grade7_8.csv`
- Admin review workflow for CSV and PDF imports
- Word management and correction tools
- Student quiz modes:
  - match words with meanings
  - rearrange jumbled words
  - fill in missing letters
  - write the meaning of given words
- Random mixed quiz mode
- Difficulty filtering
- Timed tests
- Quiz scoring and history
- Progress tracking
- Weak-word review

## Architecture

### Backend

- `backend/app/main.py`: app startup, database bootstrap, default CSV seeding
- `backend/app/models.py`: SQLAlchemy models for words, imports, quiz attempts, and student stats
- `backend/app/api/admin.py`: admin dashboard, imports, review workflow, word management
- `backend/app/api/quiz.py`: quiz generation, submission, progress endpoints
- `backend/app/services/parser.py`: CSV and PDF parsing
- `backend/app/services/quiz.py`: quiz generation and answer checking

### Frontend

- `frontend/src/pages/StudentPage.jsx`: quiz setup, quiz session, results, progress
- `frontend/src/pages/AdminPage.jsx`: upload/review/import workflow and word bank management
- `frontend/src/App.jsx`: top-level navigation
- `frontend/src/lib/api.js`: Axios API client

### Data model

- `words`: canonical spelling bee word bank
- `import_batches`: uploaded or seeded import jobs
- `import_items`: parser output rows for admin review
- `quiz_attempts`: per-quiz score summaries
- `quiz_answers`: question-level answer details
- `student_word_stats`: per-student accuracy by word

## File structure

```text
.
├── backend
│   ├── app
│   │   ├── api
│   │   ├── services
│   │   ├── db.py
│   │   ├── main.py
│   │   ├── models.py
│   │   └── schemas.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend
│   ├── src
│   │   ├── lib
│   │   └── pages
│   ├── Dockerfile
│   └── nginx.conf
├── Spelling_Bee_2026_Grade7_8.csv
├── docker-compose.yml
└── README.md
```

## Running with Docker Compose

### 1. Requirements

- Ubuntu LXC container with Docker Engine and Docker Compose plugin installed
- Ports `8000` and `8080` available on the LXC guest

### 2. Start the app

From the project root:

```bash
docker compose up --build -d
```

### 3. Open the app

- Frontend: `http://YOUR_LXC_IP:8080`
- Backend health check: `http://YOUR_LXC_IP:8000/api/health`

## Ubuntu LXC setup steps

Example setup on Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Log out and back in after adding your user to the `docker` group.

If your LXC is unprivileged, make sure Docker is supported in that container configuration.

## Data import workflow

### Automatic seed import

On first backend start, if the database is empty, the app loads `Spelling_Bee_2026_Grade7_8.csv` from the Docker-mounted seed path and inserts those words into the word bank.

### Admin review import

From the Admin screen you can:

- load the bundled CSV as a review batch
- upload a new CSV file
- upload a PDF and review parser output
- correct parsed rows
- approve or reject entries
- commit approved rows into the main word bank

## Development

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Run With systemd

This repo includes `systemd` units for the backend and frontend, plus a target that starts both together.

### Service files

- `deploy/systemd/sbee-backend.service`
- `deploy/systemd/sbee-frontend.service`
- `deploy/systemd/sbee.target`

### Install and enable

The install script copies the unit files into `/etc/systemd/system`, reloads `systemd`, and enables the app target on boot.

```bash
cd /home/faa/sbee
chmod +x scripts/install-systemd-services.sh
sudo ./scripts/install-systemd-services.sh
```

### Manage the app

```bash
sudo systemctl status sbee.target sbee-backend.service sbee-frontend.service
sudo systemctl restart sbee.target
sudo journalctl -u sbee-backend.service -u sbee-frontend.service -f
```

### Notes

- The backend service runs from `backend/.venv` on port `8000`
- The frontend service rebuilds `frontend/dist` before starting and serves it on port `8080`
- The units are currently configured for user `faa` and project path `/home/faa/sbee`

## Notes

- SQLite data is stored in `backend/data/spellingbee.db`
- The backend seed CSV is mounted into the container through `docker-compose.yml`
- The admin review queue is intended to catch PDF parsing mistakes before import
