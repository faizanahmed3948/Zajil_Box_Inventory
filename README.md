# BoxTrack

**One order in. Every box numbered, labelled and tracked.**

![Creating an order for six boxes: the app makes six barcode stickers, then the dashboard and analytics update](docs/order-to-stickers.gif)

A box/order/invoice inventory tracker for Zajil Fiber Glass, built as a PWA.

The backend is written in **Python (FastAPI)** with **SQLite** (swappable to
Postgres) and real-time sync over **WebSockets**. It replaces what used to
be a Firebase (Firestore + Auth) backend.

## Follow one order

Noon asks for six delivery boxes. Here is what happens next:

1. Someone picks **Noon**, types **6** and presses **Generate boxes + stickers**.
2. The app creates six boxes, each with its own serial number.
3. Six stickers appear, each with a barcode for the scanner and a QR code for a phone.
4. Everyone else who has the app open sees the new boxes at once, with no refresh.
5. The dashboard, sales and audit history update by themselves.

## Screenshots

| | |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) Real-time dashboard & activity feed | ![Orders](docs/screenshots/orders.png) Orders — one click generates boxes + stickers |
| ![Stickers](docs/screenshots/stickers.png) Auto-generated barcode stickers per box | ![Sales & Revenue](docs/screenshots/sales-revenue.png) Sales & revenue tracking |
| ![Analytics](docs/screenshots/analytics.png) Analytics dashboard | ![Sign up](docs/screenshots/auth.png) Auth & role setup |

## Who can do what

| | Employee | Admin |
|---|:---:|:---:|
| Look up, add and update boxes | Yes | Yes |
| Print stickers | Yes | Yes |
| Orders, sales and analytics | | Yes |
| Invoices and customers | | Yes |
| Read the audit history | | Yes |
| Delete records and change roles | | Yes |

The server checks this on every request, so hiding a button is never the only thing protecting the data.

## Project structure

```
backend/     Python API - auth, data storage, real-time sync
frontend/    The PWA itself (index.html + service worker + icons)
```

```mermaid
flowchart LR
    A["Phone, laptop<br>and warehouse PC"] <-->|live updates| B["FastAPI backend<br>checks who may do what"]
    B --> C[("SQLite or<br>Postgres")]
    A --> D["Label printer"]
    E["Barcode scanner"] --> A
```

## How it works

- **Auth** - email/password accounts with JWT bearer tokens. Passwords are
  hashed with bcrypt, never stored in plain text.
- **Roles** - employees can look up, add and update boxes. Orders, sales,
  invoices, customers, the audit log and user roles are for admins. The
  backend enforces this on every request and on live updates.
- **Audit log** - append-only: entries cannot be edited or deleted, and the
  server records who made them and when.
- **Data** - a small generic document store (SQLAlchemy models in
  `backend/models.py`): every record (a box, an order, an invoice, ...) is
  a JSON document keyed by collection name + id. This keeps the API tiny
  and means new fields added on the frontend never require a database
  migration.
- **Real-time sync** - a single WebSocket endpoint (`/ws`) broadcasts the
  fresh contents of a collection to every connected client whenever
  something changes, so multiple people using the app at once see each
  other's changes immediately - no polling, no page refresh.

### Changing the engine while the car keeps driving

The app was already about 6,000 lines long when its backend moved from
Firebase to Python. Instead of rewriting all of it, the new backend speaks the
old one's language:

- **Frontend integration** - `frontend/api-client.js` is a small shim that
  exposes the same function names the app's ~6,000 lines of existing logic
  already called (`onSnapshot`, `setDoc`, `signInWithEmailAndPassword`,
  etc), just backed by calls to the Python API instead of Firebase. That
  meant migrating the backend didn't require rewriting the app itself.

## Running it locally

### 1. Backend

```bash
cd backend
python3 -m venv venv && source venv/bin/activate   # optional but recommended
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

The API is now live at `http://localhost:8000` (docs at
`http://localhost:8000/docs`). A `boxtrack.db` SQLite file is created
automatically on first run - nothing else to configure for local dev.

### 2. Frontend

The frontend is a set of static files, so any static file server works:

```bash
cd frontend
python3 -m http.server 8090
```

Open `http://localhost:8090/index.html`. It already points at
`http://localhost:8000` for the backend when running on `localhost`/
`127.0.0.1`, so signing up and logging in should work immediately.

### 3. Create an admin account

Copy `backend/.env.example` to `backend/.env`, set `ADMIN_SIGNUP_CODE` to a
code of your choice and restart the backend. Then sign up in the app, tick
"I'm registering as an Admin" and enter that code. While the code is empty,
admin sign-up is switched off.

### Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

## Deploying

- **Backend**: any host that runs a Python/ASGI app works (Render, Fly.io,
  Railway, a VPS with `uvicorn`/`gunicorn`, etc). Set the `DATABASE_URL`
  environment variable to a Postgres connection string for production use
  instead of SQLite, set `JWT_SECRET` to a long random value, and set
  `ALLOWED_ORIGINS` to your frontend's URL (see `backend/.env.example`). Until
  you set it, CORS allows every site (`*`), which is only meant for local use.
- **Frontend**: any static host works (GitHub Pages, Netlify, Vercel,
  Render static sites). After deploying the backend, update the
  `apiBase` fallback URL near the top of `frontend/index.html`'s script
  to point at your backend's public URL.

## The story behind it

BoxTrack grew out of my internship at Green Spring Recycling in summer 2026.
