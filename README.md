# Libélula

Visual monitoring of structures with computer vision: images from inspections are analyzed asynchronously and possible anomalies (concrete cracks, in the MVP) are sent to **human review**. The system never issues an autonomous structural diagnosis.

Undergraduate research project (Iniciação Científica 2026.2).

## Structure

| Folder | Content |
|---|---|
| `ml/` | Crack classifier (YOLO, classification mode) trained on SDNET2018 |
| `docs/` | Approved logical data model (`data-model.md`) |
| `backend/` | FastAPI API, analysis worker (RQ + YOLO), SQLAlchemy models and Alembic migrations (PostgreSQL 18) |
| `frontend/` | PWA (React + TypeScript, Vite) |

```mermaid
flowchart LR
  PWA["PWA"] -->|/api| API[FastAPI]
  API --> PG[(PostgreSQL)]
  API --> S3[(RustFS / S3)]
  API -->|queue| R[(Redis)]
  R --> W["Worker (YOLO)"]
  W --> PG
  W --> S3
```

*Images go to the S3 storage (RustFS), the API queues an analysis, the worker classifies the image with the active model version and, when the result is a possible anomaly, opens an occurrence for human review.*

## Running locally

Needs Docker, Python 3.12 and Node.js 20+.

1. `cp .env.example .env` and change the passwords.
2. `docker compose up -d` starts PostgreSQL, Redis and RustFS, an S3-compatible store that replaces MinIO (console at http://localhost:9001). If a PostgreSQL installed on the machine already uses port 5432, set `POSTGRES_PORT=5433` and the same port in `DATABASE_URL`.
3. Backend, from `backend/` (the API, Alembic and the worker read the repository's `.env`):

   ```bash
   python -m venv .venv && .venv/Scripts/activate   # Linux/macOS: source .venv/bin/activate
   pip install -e ".[dev]"
   alembic upgrade head
   python -m app.cli init-storage                   # creates the buckets
   uvicorn app.main:app --reload                    # http://localhost:8000/docs
   pytest
   ```

4. First access and the model, from `backend/`:

   ```bash
   python -m app.cli create-admin --email you@example.com --name "Your name"   # prints a temporary password
   python -m app.cli seed-demo --admin you@example.com                         # demo organization and project
   python -m app.cli register-model --admin you@example.com --weights best.pt        --metrics libelula_metrics.json --activate --analyze-pending               # files from the notebook run
   ```

5. Worker, in another terminal: `pip install -e ".[ml]"` (brings PyTorch), then `python -m app.worker`.
6. PWA, from `frontend/`: `npm install` and `npm run dev` (https://localhost:5173, with a self-signed certificate: accept the browser warning once; `/api` is proxied to port 8000). Sign in, change the temporary password, send photos, then review the occurrences.

### A phone as the helmet camera

Any phone on the same Wi-Fi can act as a device and send photos on the project's collection schedule.

1. As Admin, in *Dispositivos*, register a device of type *Dispositivo móvel de teste* and copy the pairing link shown with the credential.
2. As Responsável or Admin, allocate it to the project (*Dispositivos* in the project) and define the collection window (*Coleta*).
3. On the phone, open the pairing link, replacing `localhost` with the PC's address that `npm run dev` prints as *Network* (for example `https://192.168.0.10:5173/dispositivo#cred=…`). Accept the certificate warning: the camera only works over HTTPS.
4. Tap *Iniciar coleta*. Inside the window the phone takes a photo every interval and sends it to `POST /api/device/images`; outside it, nothing is captured, and the API refuses captures outside the window anyway.

If Windows asks, allow Node.js through the firewall on private networks, or the phone cannot reach the PC.

Images sent while no model is active wait as `RECEIVED`; `python -m app.cli analyze-pending` queues them, and also re-sends analyses left in the queue if Redis was down.

## Training the model

1. Download [SDNET2018](https://doi.org/10.15142/T3TD19) and zip the folder that contains `D`, `P` and `W`.
2. Upload it to Google Drive as `My Drive/libelula/SDNET2018.zip`.
3. Open `ml/train_sdnet2018.ipynb` in Google Colab, select a T4 GPU and run all.

Split manifest, weights and metrics are saved to `My Drive/libelula/runs/`. Datasets and model weights are never committed.

## Dataset reference

DORAFSHAN, S.; THOMAS, R. J.; MAGUIRE, M. SDNET2018: An annotated image dataset for non-contact concrete crack detection using deep convolutional neural networks. *Data in Brief*, v. 21, p. 1664–1668, 2018. DOI: [10.1016/j.dib.2018.11.015](https://doi.org/10.1016/j.dib.2018.11.015).
