# Libélula

Visual monitoring of structures with computer vision: images from inspections are analyzed asynchronously and possible anomalies (concrete cracks, in the MVP) are sent to **human review**. The system never issues an autonomous structural diagnosis.

Undergraduate research project (Iniciação Científica 2026.2).

## Structure

| Folder | Content |
|---|---|
| `ml/` | Crack classifier (YOLO, classification mode) trained on SDNET2018 |
| `docs/` | Approved logical data model (`data-model.md`) |
| `backend/` | SQLAlchemy models of every table and Alembic setup (PostgreSQL 18) |

API (FastAPI), PWA (React + TypeScript) and the other Compose services (MinIO, Redis) come next.

## Training the model

1. Download [SDNET2018](https://doi.org/10.15142/T3TD19) and zip the folder that contains `D`, `P` and `W`.
2. Upload it to Google Drive as `My Drive/libelula/SDNET2018.zip`.
3. Open `ml/train_sdnet2018.ipynb` in Google Colab, select a T4 GPU and run all.

Split manifest, weights and metrics are saved to `My Drive/libelula/runs/`. Datasets and model weights are never committed.

## Dataset reference

DORAFSHAN, S.; THOMAS, R. J.; MAGUIRE, M. SDNET2018: An annotated image dataset for non-contact concrete crack detection using deep convolutional neural networks. *Data in Brief*, v. 21, p. 1664–1668, 2018. DOI: [10.1016/j.dib.2018.11.015](https://doi.org/10.1016/j.dib.2018.11.015).
