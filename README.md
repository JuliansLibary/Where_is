# Where_is 🔍

**Jarvis-artiges Objekt-Gedächtnis für Zuhause.**
Deckenkamera → KI-Vision → "Jarvis, wo ist mein Schlüssel?"

---

## Übersicht

Where_is kombiniert ein visuelles Objekt-Gedächtnis mit einem konversationalen Sprachinterface:

| Schicht | Technologie |
|---|---|
| Kamera-Ingestion | RTSP → OpenCV |
| Objekterkennung | YOLOv8 |
| Tracking | ByteTrack |
| Re-Identification | CLIP (ViT-B/32) |
| Positionsmapping | Homographie |
| Datenbank | PostgreSQL + pgvector |
| Backend API | FastAPI |
| Spracherkennung | Whisper |
| Dialogsteuerung | Regelbasierter NLU |
| Sprachausgabe | Coqui TTS |
| Frontend | React 18 + TypeScript |

**Datenschutz:** Kein Video wird gespeichert. Nur Metadaten (Positionen, Zeitstempel, Embeddings).

---

## Schnellstart

### Voraussetzungen
- Docker + Docker Compose
- (Optional) NVIDIA GPU für schnellere Inferenz

### 1. Repository klonen & starten

```bash
git clone <repo-url>
cd Where_is

# Konfiguration anlegen
cp .env.example .env
# .env nach Bedarf anpassen (RTSP_URL, Passwörter, ...)

# Alle Services starten (mit Mock-Kamera für Tests)
make up-mock

# Oder mit echter Kamera:
MOCK_MODE=false make up
```

### 2. Zugriff

| Service | URL |
|---|---|
| **Frontend (App)** | http://localhost:3000 |
| **Backend API** | http://localhost:8000 |
| **API Docs (Swagger)** | http://localhost:8000/docs |
| **Voice Service** | http://localhost:8001 |

---

## Architektur

```
┌─────────────────────────────────────────────────────────┐
│                        Frontend                          │
│         React App · LiveView · Inventar · Suche         │
└────────────────────────┬────────────────────────────────┘
                         │ HTTP + WebSocket
┌────────────────────────▼────────────────────────────────┐
│                    Backend API                           │
│              FastAPI · PostgreSQL + pgvector             │
└──────────┬──────────────────────────────┬───────────────┘
           │ HTTP (Observations)           │ HTTP (Dialog)
┌──────────▼──────────┐       ┌───────────▼───────────────┐
│   Vision Pipeline   │       │      Voice Service         │
│ RTSP→YOLO→Track→   │       │  Whisper→NLU→Dialog→TTS   │
│ CLIP→Homographie   │       │                            │
└─────────────────────┘       └────────────────────────────┘
           │
    ┌──────▼──────┐
    │  IP-Kamera  │
    │  (RTSP 4K)  │
    └─────────────┘
```

---

## Konfiguration

Alle Einstellungen in `.env` (Vorlage: `.env.example`):

```bash
# Kamera
RTSP_URL=rtsp://192.168.1.100:554/stream
MOCK_MODE=false          # true = synthetische Frames (kein RTSP nötig)

# Datenschutz
SNAPSHOTS_ENABLED=false  # Keine Bilder speichern (Standard)

# Whisper-Genauigkeit (tiny/base/small/medium/large)
WHISPER_MODEL=base
```

---

## Sprachbefehle (Jarvis)

| Absicht | Beispiele |
|---|---|
| Objekt finden | "Jarvis, wo ist mein Teller?" |
| Sichtbarkeit prüfen | "Siehst du gerade meinen Schlüssel?" |
| Objekt benennen | "Dieses Objekt heißt Julians Schlüssel" |
| Systemstatus | "Jarvis, wie spät ist es?" / "Bist du aktiv?" |

---

## Kamera kalibrieren

Für korrekte Raumkoordinaten muss die Homographie einmalig kalibriert werden:

1. Lege 4+ Objekte an bekannte Raumkoordinaten (z. B. Ecken eines Tisches).
2. Öffne **Einstellungen → Kamera → Kalibrierung** in der App.
3. Markiere die Punkte im Live-Bild und gib die echten Koordinaten ein.
4. Das System berechnet die Homographie-Matrix automatisch.

---

## Eigene Objekte hinzufügen

### Per App
1. Öffne **Inventar → Neues Objekt**
2. Halte das Objekt in die Kamera
3. Tippe "Benennen" und gib einen Namen ein

### Per Sprache
```
"Jarvis, dieses Objekt heißt Julians Schlüssel"
```
→ Das System erkennt das Objekt im Zentrum des Bildes und legt es an.

---

## Entwicklung

```bash
# Backend lokal starten (ohne Docker)
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload

# Frontend lokal
cd frontend
npm install
npm run dev

# Vision Pipeline (Mock-Modus)
cd vision
pip install -r requirements.txt
MOCK_MODE=true python pipeline/main.py
```

---

## Datenbankschema

```
categories ──< objects >── object_embeddings
                  │
              object_observations
                  │
               cameras
```

Alle Einträge haben UUIDs als Primary Keys. Keine Video-Dateien in der DB.

---

## Datenschutz & Sicherheit

- **Kein Video gespeichert** – Frames werden nur im RAM verarbeitet und sofort verworfen.
- **Nur Metadaten** – Position, Zeitstempel, anonymisierte Embeddings.
- **Lokaler Betrieb** – Alle KI-Modelle laufen on-premise, kein Cloud-Zwang.
- **Optionale Snapshots** – Standardmäßig deaktiviert. Wenn aktiviert: 7 Tage Retention.
- **Authentifizierung** – JWT-basiert, nur im lokalen Netz ohne VPN empfohlen.

---

## Lizenz

MIT
