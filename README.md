# OpenWatch NVR

Open-source, zero-subscription, self-hosted home and farm security camera NVR.

OpenWatch records locally, tags clips with free on-device AI, and gives family a phone-friendly viewer. No monthly camera cloud plan is required to watch live video or download clips from your own computer.

## How the pieces fit

- **Recorder**: must run on an always-on computer that can reach the cameras. This is the FastAPI backend. It stores clips, talks to cameras, and can serve the web UI itself.
- **Web version**: a static viewer. Open it in any browser, try the simulated demo with no server, or connect to your own recorder. A page served over HTTPS can only call an HTTPS recorder address, such as the Cloudflare Tunnel URL below.
- **Android app**: the same viewer in an installable app. It remembers the recorder address and can use a home-network `http://` address as well as an HTTPS tunnel.

The Android app and the hosted web version are viewers. They do not record cameras by themselves.

Built first for:

- **Arlo Pro 6 2K** (`VMC4070`) — battery, wire-free
- **Arlo Essential Pan Tilt Outdoor 2K** (`VMC3083`) — wired, 360° pan / 180° tilt

Also supports **Ring**, any **RTSP/ONVIF** camera (Reolink, Amcrest, Tapo, Wyze RTSP, and similar), and a built-in **simulated demo camera** so you can try every screen before entering credentials.

## What you get

- FastAPI + SQLite + FFmpeg backend
- Pluggable adapters: Arlo, Ring, RTSP/ONVIF, Demo
- Local MP4 clips and JPEG thumbnails under `./data/recordings/`
- Retention by days and max GB, with automatic pruning
- Local object tagging: `person`, `vehicle`, `animal`, `package`, `motion`
- Free `ntfy` phone alerts with camera name, tag, thumbnail, and clip link
- Admin and Family Viewer logins
- Dark PWA viewer for phone, tablet, and desktop
- Docker Compose and native start scripts for macOS, Windows, and Linux
- Optional macOS `launchd` helper that keeps a Mac awake and starts the NVR at login

## Quick start

Requirements: Python 3.12+, Node.js 20+, FFmpeg.

### macOS

```bash
chmod +x scripts/*.sh
./scripts/start-mac.sh
```

Open [http://127.0.0.1:8787](http://127.0.0.1:8787). The first visit is the onboarding wizard: create an admin password, optionally create a Family Viewer account, and leave demo cameras on if you want to click around immediately.

On macOS, including Intel Macs still on 10.15 Catalina, install the optional Arlo bridge with the wheel-based helper after the virtualenv exists:

```bash
./scripts/install-arlo-mac.sh
```

That is the same as this one-line copy-paste command:

```bash
.venv/bin/python -m pip install --only-binary=cryptography,curl_cffi,pycryptodome "pyaarlo==0.8.0.27" "cryptography==48.0.1"
```

`requirements.txt` asks for `cryptography>=43.0.0`. The Mac helper pins `cryptography==48.0.1` so pip can keep a prebuilt wheel instead of compiling a newer source package. You can also start with `./scripts/start-mac.sh --with-arlo`. Linux installs stay on `requirements-arlo.txt`.

To keep a Mac running 24/7:

```bash
./scripts/install-mac-launchd.sh
```

That installs a LaunchAgent which starts OpenWatch at login and runs it under `caffeinate` so the machine stays awake.

### Linux

```bash
chmod +x scripts/*.sh
./scripts/start-linux.sh
```

### Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-windows.ps1
```

### Docker Compose

```bash
docker compose up --build
```

Remote family access with a free Cloudflare quick tunnel:

```bash
docker compose --profile tunnel up --build
```

Watch the `cloudflared` logs for the `https://….trycloudflare.com` URL, then paste that URL into **Settings → Cloudflare Tunnel**.

Data lives in `./data` (database, recordings, thumbnails, local secrets). Back that folder up if the clips matter.

## First-run setup

1. Open the web app.
2. Create the **Admin** username and a password of at least 8 characters. OpenWatch never ships with a default production password.
3. Optionally create a **Family Viewer** account. That role can watch live cameras, view and download clips, and receive alerts. It cannot change cameras, arm mode, users, or settings.
4. Leave **simulated farm demo cameras** enabled for a dry run:
   - Farm Gate — Arlo Pro 6 (`VMC4070`)
   - Barn Eave PTZ — Arlo `VMC3083`
   - Driveway — RTSP

After setup, sign in and use **Live**, **Events**, **Cameras**, and **Settings**. On a phone, use the browser menu **Add to Home Screen** so the PWA opens like an app.

## Arlo Pro 6 and VMC3083

The preferred Arlo path in this project is experimental **Arlo direct**: the recorder listens on the camera Wi-Fi and does not use an Arlo account. It is off by default. Arlo login through the unofficial [`pyaarlo`](https://github.com/twrecked/pyaarlo) library remains an optional second choice, pinned at `0.8.0.27`. That library lists the Pro 6 model `VMC4070`. It does **not** list `VMC3083` and it has no pan/tilt API, so Essential Pan Tilt movement is not available through OpenWatch today. Arlo support has **not** been verified with real cameras in this repository.

**Do not sign OpenWatch in with the owner’s primary Arlo login if you can avoid it.** Arlo often allows only one active session, and a second login can kick the official phone app offline.

Recommended Friend-account setup:

1. Create a free secondary Arlo account (a spare email is enough).
2. In the official Arlo app, invite that account as a **Friend** and grant camera access.
3. Turn on 2FA for the Friend account. Use email or SMS codes. This pyaarlo path asks you to type the code in OpenWatch.
4. Install the optional bridge. On a Mac:

   ```bash
   ./scripts/install-arlo-mac.sh
   ```

   One-line copy-paste equivalent:

   ```bash
   .venv/bin/python -m pip install --only-binary=cryptography,curl_cffi,pycryptodome "pyaarlo==0.8.0.27" "cryptography==48.0.1"
   ```

   On Linux: `.venv/bin/python -m pip install -r requirements-arlo.txt`

5. Restart OpenWatch, sign in as admin, open **Cameras → Arlo login**, enter the Friend account, and complete the email or SMS 2FA prompt.

Camera notes:

- **VMC4070 / Arlo Pro 6** is battery powered. Live view is on-demand so the camera is not streaming all day. Battery and signal badges come from the Arlo session when the bridge is connected. pyaarlo 0.8.0.27 lists this model.
- **VMC3083** is the wired pan/tilt model. Demo cameras still show the on-screen D-pad. pyaarlo 0.8.0.27 does not list this model and has no pan/tilt API, so a real VMC3083 cannot be moved from OpenWatch through Arlo login today.

If `pyaarlo` is not installed, the rest of OpenWatch still runs. The Arlo wizard shows a clear install message instead of crashing.

## Ring

Ring support is a pluggable adapter that uses the unofficial [`ring-doorbell`](https://github.com/python-ring-doorbell/python-ring-doorbell) library. Ring support has **not** been verified with real cameras in this repository.

**Looking for a tester:** If you have a Ring camera and want to try this out, please [open an issue](https://github.com/rudemeanguy-pixel/openwatch-nvr/issues/new) with your model and what worked (or broke) — that's the main missing piece before marking Ring verified.

```bash
.venv/bin/pip install ring-doorbell
```

Then **Cameras → Add Ring**, sign in, and enter the 2FA code Ring sends by text or email. After the first successful login, OpenWatch stores the refresh token locally in encrypted form under `./data`.

A `ring-client-api` helper can be used later as an alternate bridge; v1 talks to Ring through the Python adapter and the same setup wizard.

## RTSP / ONVIF

Any camera that exposes `rtsp://` or `rtsps://` works without a vendor cloud account.

1. Enable RTSP in the camera’s own app.
2. In OpenWatch, **Cameras → Add RTSP**.
3. Paste a URL such as `rtsp://user:password@192.168.1.40:554/stream1`.
4. Optionally note an ONVIF device URL for your own records.

OpenWatch uses FFmpeg for snapshots, MJPEG live view, and motion-triggered MP4 clips.

## Demo cameras

Demo mode generates live animated farm feeds, PTZ movement, sample motion events, and tagged clips. Use it to train family members or to confirm the recorder, PWA, and alerts before the real cameras are online.

Toggle demo cameras from **Cameras → Demo cameras**. **Simulate person event** writes a fresh tagged clip immediately.

## Local AI tagging

If `ultralytics` is installed, OpenWatch uses YOLOv8n on CPU:

```bash
.venv/bin/pip install ultralytics onnxruntime
```

If YOLO is not installed, OpenWatch falls back to an OpenCV/Pillow motion pipeline and still labels every clip. No GPU is required. Demo clips also carry scene hints so the timeline filters are useful on first run.

## Phone alerts with ntfy

1. Install the free [ntfy](https://ntfy.sh) app on the phones that should get alerts.
2. Subscribe to a private topic name that is hard to guess.
3. In OpenWatch **Settings**, enable ntfy, keep `https://ntfy.sh` or point at a self-hosted server, and paste the topic.
4. Send a test alert.

When a clip is recorded and the system is armed, OpenWatch pushes the camera name, AI tag, thumbnail, and a link to the clip.

## Remote family access with Cloudflare Tunnel

Family members should not need a VPN client.

1. Install [`cloudflared`](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/).
2. Start a free quick tunnel:

   ```bash
   cloudflared tunnel --url http://127.0.0.1:8787
   ```

   Or use `docker compose --profile tunnel up`.

3. Copy the HTTPS URL into **Settings → Cloudflare Tunnel** so alert links open the right host.
4. Click **Copy Family Share Link** and send it, plus the Family Viewer username and password, to the person who needs access.

For a stable hostname, create a named Cloudflare Tunnel and point it at port `8787`. Keep the OpenWatch login enabled; the tunnel only exposes the PWA.

## Arm modes and schedules

- **Armed Away** — record motion and send alerts
- **Armed Home** — record, but skip generic motion-only phone alerts
- **Disarmed** — live view stays available; new alert pushes are held

Per-camera **Motion** and **Alerts** toggles live on the Cameras page. Settings also includes a simple day/night schedule flag for later automation.

## Storage

Clips and thumbnails stay on this computer:

```
data/
  openwatch.db
  recordings/<camera-id>/<date>/event-<id>.mp4
  thumbnails/<camera-id>/<date>/event-<id>.jpg
```

Set **keep last N days** and **max GB** in Settings. OpenWatch deletes the oldest clips first when either limit is hit.

## Optional packages

```bash
pip install -r requirements-optional.txt
```

| Package | Purpose |
| --- | --- |
| `pyaarlo` | Arlo discovery, battery, streams, PTZ |
| `ring-doorbell` | Ring discovery, snapshots, events |
| `ultralytics` / `onnxruntime` | YOLOv8n local object detection |

## Static web viewer and Android app

Build the static viewer:

```bash
cd frontend
npm install
npm run build:static
```

Host `frontend/dist-static` on any static host, at `/` or a subpath. The first screen offers **Try the demo** or **Connect to my OpenWatch**.

To let that hosted viewer call a recorder, set the viewer origin on the recorder:

```bash
OPENWATCH_CORS_ORIGINS=https://viewer.example.com,https://localhost
```

`https://localhost` is the Android app origin. Do not set CORS to `*`.

The Android project lives in `frontend/android`. Package id: `app.openwatch.nvr`. Release signing uses environment variables, never committed keys:

- `OPENWATCH_ANDROID_KEYSTORE`
- `OPENWATCH_ANDROID_KEYSTORE_PASSWORD`
- `OPENWATCH_ANDROID_KEY_ALIAS`
- `OPENWATCH_ANDROID_KEY_PASSWORD`

Later APKs must be signed with the same keystore or Android will refuse to install them over an earlier copy.

See [docs/first-real-camera-test.md](docs/first-real-camera-test.md) for a first Pro 6 attempt from a MacBook.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
cd frontend && npm install && npm run build
```

Backend: `uvicorn backend.main:app --reload --port 8787`  
Frontend dev server: `cd frontend && npm run dev` (proxies `/api` to port 8787)

## Security notes

- Create real passwords in the onboarding wizard. Do not reuse a camera-vendor password.
- Bridge credentials are stored encrypted on disk under `./data`, not in git.
- Family Viewer accounts cannot change arm mode, cameras, users, or alert settings.
- Put the recorder on your LAN, expose it only through Cloudflare Tunnel (or another reverse proxy you control), and use a private ntfy topic.

## License

MIT. See [LICENSE](LICENSE).
