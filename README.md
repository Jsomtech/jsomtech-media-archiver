# JSOMTECH MEDIA ARCHIVE

> **"Your Creative History. Organized. Preserved. Accessible."**

**Company:** JSOMTECH – Digital Solutions & Technology Innovation  
**Website:** [https://jsomtech.com](https://jsomtech.com)  
**Facebook Page:** [https://www.facebook.com/Jsomtech](https://www.facebook.com/Jsomtech)

---

## Interface Preview

### Executive Dashboard Overview
![JSOMTECH MEDIA ARCHIVE — Dashboard Overview](docs/screenshots/dashboard-overview.png)

### Image Gallery (Masonry & Grid Archive)
![JSOMTECH MEDIA ARCHIVE — Image Gallery](docs/screenshots/image-gallery.png)

### Behance Portfolio Automation Hub
![JSOMTECH MEDIA ARCHIVE — Behance Portfolio Hub](docs/screenshots/behance-portfolio.png)

### 10-Step Chrome Behance Upload Assistant
![JSOMTECH MEDIA ARCHIVE — Chrome Behance Upload Assistant](docs/screenshots/chrome-upload-assistant.png)

---

## Overview

**JSOMTECH MEDIA ARCHIVE** is a production-ready local web application and digital asset archiving system built to connect to your official Facebook Page via the **Meta Graph API**, automatically download all accessible published posters and carousel graphics, verify and organize them by publication year and month, detect SHA-256 duplicates, prepare curated **Behance Portfolio** packages, and export streaming ZIP/CSV archives.

### Key Capabilities

- **Official Meta Graph API Integration (Backend-Only):** Validates User Access Tokens, Page Access Tokens, and App ID/Secret (`/debug_token` + HMAC `appsecret_proof`), auto-discovers managed Pages via `/me/accounts`, supports configurable Meta Graph API versions, and never exposes tokens in frontend code, network responses, or logs.
- **Automatic Bulk Poster Downloader:** Follows Facebook's official `paging.next` cursor URLs, extracts single-photo posts and multi-image carousels (`subattachments`), upgrades to original highest resolution via `/{photo_id}?fields=images` when exposed, ignores text-only posts, validates images with Pillow, retries transient errors with exponential backoff, and supports **Pause, Resume, Cancel, and Interrupted Crash Recovery** with live **Server-Sent Events (SSE)** progress.
- **Automatic Archive Directory Structure:** Organizes verified images into `JSOMTECH_MEDIA_ARCHIVE/Posters/YYYY/MM/` with descriptive filenames (`JSOMTECH_2026_12_30_POST123_IMAGE01.jpg`), preserves untouched copies in `Original_Images/`, and maintains `Metadata/`, `Duplicate_Reports/`, `Exports/`, and sanitized `Logs/`.
- **Enterprise Dashboard & Gallery:** 9-page React + TypeScript + Tailwind CSS dashboard featuring JSOMTECH brand colors (`#002244`, `#1A2853`, `#97F827`), Recharts analytics (strictly real SQLite data — zero mock data), Grid & Masonry image gallery with full-screen lightbox preview, search/filters, multi-select bulk download, and confirmation-gated deletion.
- **SHA-256 Duplicate Detection:** Prevents overwriting or storing duplicate posters while recording exact duplicates, duplicate attachments, and existing-file hits with downloadable CSV/JSON reports. Originals are never auto-deleted.
- **Export Center (Streaming ZIP + CSV):** Exports all images, grouped by year, grouped by month, selected images, images + metadata CSV, or complete archive backups without loading all files into memory.
- **Behance Portfolio Automation Studio (Upgraded):**
  - **Honest Behance API Capability Integration:** Explicitly discloses that Adobe permanently retired the legacy public Behance REST API and does not offer third-party programmatic project publishing; links your official `https://www.behance.net/<username>` profile separately from Facebook credentials and never simulates publication.
  - **Smart Collections:** Auto-classifies archived posters into 8 categories (*Brand Identity, Social Media Campaigns, Advertising Posters, Event Graphics, Promotional Designs, Digital Products, UI/UX Designs, Other Creative Work*) with full **Merge**, **Split**, **Rename**, and **Edit** controls.
  - **AI-Powered Project Builder:** Extracts real dominant HEX color palettes via Pillow, inspects verified poster dimensions & captions without fabricating clients or unverified metrics, generates all 10 Behance case-study sections, builds agency-grade showcase layouts (full-width, 2-up/3-up grids, device & billboard mockups, before/after splits), and prevents duplicate projects.
  - **Retina Cover Design Generator:** Renders Behance-spec **1616×1264 px** (2× Retina) and **808×632 px** covers across 4 templates (*Landscape Portfolio Cover, Campaign Preview, Brand Identity Preview, Multi-Poster Composition*) while proportionally containing original artwork with zero logo or typography distortion.
  - **7-State Publishing Queue & Behance-Ready ZIP Packages:** Enforces full pre-publish preview and explicit user approval across `Draft`, `AI Processing`, `Ready for Review`, `Approved`, `Ready for Behance Upload`, `Upload in Progress`, `Published`, and `Failed`, exporting a complete Behance upload ZIP (`00_COVER/`, `01_PRESENTATION_PLATES/`, `02_OPTIMIZED_POSTERS/`, `02_ORIGINAL_POSTERS/`, `03_PROJECT_COPY/`, `README_BEHANCE_UPLOAD.md`) with full publishing audit logs.
  - **Windows Chrome Behance Upload Assistant (10-Step Guided Workflow):** Detects Google Chrome on Windows, opens `https://www.behance.net/portfolio/editor` directly inside your **existing logged-in default Chrome profile** (never asks for Behance passwords, never touches cookies/tokens, never bypasses security or automates final publishing), validates all sRGB-optimized images & ZIP integrity, opens your organized `Ready_To_Upload/` folder in Windows File Explorer, provides one-click Copy Title / Description / Creative Fields / Tags buttons + an interactive upload checklist, and saves your final published Behance project URL.

---

## Architecture & Repository Layout

```text
jsomtech-media-archive/
├── backend/
│   ├── app/          # Configuration, Fernet credential encryption, URL/path security, Pydantic schemas
│   ├── api/          # FastAPI routers (dashboard, connection, posts, gallery, downloader SSE, duplicates, collections, exports, settings)
│   ├── services/     # Meta Graph API client, async DownloadEngine, ArchiveStorageService, streaming ExportService
│   ├── models/       # 12 SQLAlchemy 2.0 ORM tables with indexes & unique constraints
│   ├── database/     # SQLite WAL engine, session factory, initial seeding
│   ├── tests/        # Automated pytest suite with mocked Meta Graph API responses
│   └── main.py       # FastAPI entrypoint with lifespan recovery & graceful shutdown
├── frontend/
│   ├── src/          # React + TypeScript + Tailwind CSS + Lucide + Recharts UI
│   ├── public/
│   └── package.json
├── storage/
│   └── JSOMTECH_MEDIA_ARCHIVE/
│       ├── Posters/  # 2024/, 2025/, 2026/, 2027/ (+ dynamic YYYY/MM/)
│       ├── Original_Images/
│       ├── Duplicate_Reports/
│       ├── Metadata/
│       ├── Exports/
│       └── Logs/
├── scripts/
│   ├── downloader.py    # Headless CLI downloader option
│   └── init_archive.py  # Storage & SQLite initializer
├── .env.example
├── .gitignore
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
├── install.bat
├── start.bat
└── README.md
```

---

## Windows 10 / 11 Quick Start

### Prerequisites
- **Python 3.11+** (with *Add Python to PATH* checked)
- **Node.js 18+ / 20+ / 22+ LTS** (includes `npm`)

### 1. Automated Installation
Double-click **`install.bat`** (or run it in Command Prompt / PowerShell):

```bat
install.bat
```

This automatically verifies Python and Node.js, creates `.venv`, installs Python and React dependencies, builds the frontend, creates `.env` from `.env.example`, and initializes `storage/JSOMTECH_MEDIA_ARCHIVE/` and SQLite.

### 2. Launch the Application
Double-click **`start.bat`**:

```bat
start.bat
```

This starts:
- **FastAPI Backend:** `http://127.0.0.1:8000`
- **React Dashboard:** `http://127.0.0.1:5175` (opens automatically in your browser)

---

## Configuring Meta Graph API Credentials

You can configure credentials in **either** of two secure ways (both remain strictly backend-only):

### Option A: Dashboard Setup UI (Recommended)
1. Open the app and click **Facebook Connection** in the sidebar.
2. Enter your credentials (encrypted at rest in SQLite using Fernet symmetric encryption with a local key in `storage/.secret_key`):
   - **Page ID & Page Access Token** *(required for archiving)*
   - **User Access Token** *(optional — enables one-click **Discover My Facebook Pages** via `/me/accounts`)*
   - **App ID & App Secret** *(optional — enables `/debug_token` scope/expiry checks and HMAC `appsecret_proof`)*
   - **Meta Graph API Version** *(set to the current version supported by your Meta App, e.g., `v22.0`)*
3. Click **Save Credentials Securely**, then click **Test Meta Connection**.

### Option B: `.env` File
Copy `.env.example` to `.env` and populate:

```env
META_APP_ID=
META_APP_SECRET=
META_USER_ACCESS_TOKEN=
META_PAGE_ID=
META_PAGE_ACCESS_TOKEN=
META_GRAPH_API_VERSION=v22.0
```

> **Security Guarantee:** `.env` and `storage/.secret_key` are excluded in `.gitignore`. Tokens are never serialized to frontend responses, never stored in browser storage, and automatically redacted from all logs.

### Recommended Meta Graph API Permissions
Ensure your Meta App / Page Token has Page admin authorization with:
- `pages_show_list`
- `pages_read_engagement`

*(Note: The application strictly respects official Meta Graph API access boundaries and rate limits. Only published posts and media accessible to your Page permissions can be retrieved.)*

---

## Archiving Your JSOMTECH Posters

1. Open **Overview** or **Bulk Downloader**.
2. Click **`DOWNLOAD ALL POSTERS`**.
3. Watch real-time progress via live Server-Sent Events (API pages fetched, posts scanned, posters archived, SHA-256 duplicates skipped, and bytes saved).
4. Pause, Resume, Cancel, or Retry Failed downloads at any time without restarting your archive.
5. Visit **Image Gallery**, **Collections (Behance Prep)**, and **Export Center** to filter, curate, and download ZIP/CSV packages.

### Optional Headless CLI Mode
```bat
.venv\Scripts\python.exe scripts\downloader.py
```

---

## Using the Chrome Behance Upload Assistant (Windows)

Because Adobe retired the public Behance publishing API, JSOMTECH MEDIA ARCHIVE includes a compliant 10-step **Chrome Behance Upload Assistant** tailored for Windows users already logged into Behance in Google Chrome:

1. Open **Behance Studio -> Chrome Upload** in the sidebar.
2. **Step 1–4:** Select a Behance project (or build one from a Facebook Collection), review/edit the title, description, creative fields, and tags, preview the Retina `1616×1264` cover, and inspect the `1400px` presentation plates.
3. **Step 5 (Export & Organize):** Click **Export & Organize Project Files**. The backend optimizes images to sRGB without distorting logos or typography, verifies every image with Pillow and every ZIP with CRC validation, and builds an organized drag-and-drop folder under `storage/JSOMTECH_MEDIA_ARCHIVE/Behance_Portfolio/Ready_To_Upload/<project>/`.
4. **Step 6 (Open Chrome):** Click **Open Behance in Chrome** to open `https://www.behance.net/portfolio/editor` directly in your **existing default Google Chrome profile** (preserving your Behance login — no cookies, passwords, or private data are ever read or stored). Click **Open Export Folder** to open the prepared files side-by-side in Windows File Explorer.
5. **Steps 7–8 (Manual Upload & Checklist):** Use the interactive upload checklist and one-click **Copy Title**, **Copy Description**, **Copy Creative Fields**, and **Copy Tags** buttons to upload and publish manually inside Behance.
6. **Steps 9–10 (Confirm & Save URL):** Confirm publishing is complete, paste your live Behance project URL (`https://www.behance.net/gallery/...`), and click **Mark as Published** to record it permanently in **Published Projects**.

### Express 1-Click Auto-Fill via Local Chrome Extension (`chrome-extension/`)
To skip manual file picking and copy/pasting inside Behance:
1. Open `chrome://extensions` in your normal Google Chrome browser and enable **Developer mode** (top right).
2. Click **Load unpacked** and select `jsomtech-media-archive\chrome-extension\`.
3. Click **Open Behance in Chrome** from your dashboard. A floating **JSOMTECH Behance Draft Helper** dock automatically appears on `behance.net/portfolio/editor` pre-loaded with your exact project:
   - Click **1. Auto-Fill Project Canvas (Images)** to inject your **1-File Seamless 1400px Case Study** (or all individual 1400px plates) directly into Behance.
   - Click **Continue** in Behance, then click **2. Auto-Fill Settings (Cover + Title + Tags)** in the dock.
   - Review your preview and click **Publish** manually on Behance! When Behance opens your published `/gallery/` page, click **Save This Live Behance URL to JSOMTECH** right in the dock.

---

## Running Automated Tests

The test suite uses mocked Meta Graph API responses (`respx`) and isolated temporary SQLite/storage directories — **real Facebook credentials are never required**:

```bat
.venv\Scripts\pytest.exe -v
```

---

## Docker Deployment (Optional)

```bash
cp .env.example .env
# Edit .env with your Meta credentials
docker compose up --build -d
```

Then open `http://localhost:8000`.
