# Proagromark — Local Development Setup Guide

This guide walks you through running the **complete Proagromark system locally**
on your machine before deploying to production.

---

## What You Will Run Locally

| Service | What it is | Local URL |
|---------|-----------|-----------|
| **Backend API** | Django + DRF | http://localhost:8000 |
| **API Docs** | Auto-generated Swagger UI | http://localhost:8000/api/docs/ |
| **Web App** | Next.js 14 | http://localhost:3000 |
| **Mobile App** | Expo (React Native) | Expo Go app on your phone / simulator |
| **Django Admin** | Built-in admin panel | http://localhost:8000/admin/ |

> **Database:** We use **SQLite** for local development — no PostgreSQL or Redis
> installation required. Everything runs with plain Python and Node.js.

---

## Prerequisites

Install these tools once on your machine before starting.

### 1. Python 3.11 or 3.12

```bash
# Check if already installed
python3 --version

# macOS (using Homebrew)
brew install python@3.12

# Ubuntu / Debian
sudo apt update && sudo apt install python3.12 python3.12-venv python3-pip -y

# Windows — download installer from https://python.org
# Make sure to tick "Add Python to PATH" during install
```

### 2. Node.js 18 or 20

```bash
# Check if already installed
node --version

# macOS
brew install node@20

# Ubuntu / Debian
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install nodejs -y

# Windows — download from https://nodejs.org (LTS version)
```

### 3. Git

```bash
git --version   # already installed on most systems

# Ubuntu
sudo apt install git -y
```

### 4. Expo CLI (for mobile only)

```bash
npm install -g expo-cli eas-cli
```

---

## Step 1 — Get the Code

```bash
# Unzip the folder you received
unzip proagromark_final.zip

# Enter the project
cd proagromark
```

---

## Step 2 — Backend Setup (Django + SQLite)

### 2a. Create a virtual environment

```bash
cd backend

# Create the virtual environment
python3 -m venv venv

# Activate it
# macOS / Linux:
source venv/bin/activate

# Windows (Command Prompt):
venv\Scripts\activate.bat

# Windows (PowerShell):
venv\Scripts\Activate.ps1

# You should now see (venv) at the start of your terminal prompt
```

### 2b. Install Python dependencies

```bash
# Make sure you are inside backend/ with venv activated
pip install --upgrade pip
pip install -r requirements/development.txt
```

> This installs Django, DRF, Celery, and all other backend packages.
> It takes about 1–2 minutes.

### 2c. Create the local environment file

```bash
# Go back to the project root
cd ..

# Copy the example environment file
cp .env.example .env
```

Now open `.env` in any text editor and make these **two changes only**
(everything else can stay as-is for local development):

```bash
# Change this line:
DJANGO_SETTINGS_MODULE=config.settings.development

# To this (uses SQLite instead of PostgreSQL):
DJANGO_SETTINGS_MODULE=config.settings.local
```

> We will create the `local` settings file in the next step.

### 2d. Create the local settings file (SQLite)

Create the file `backend/config/settings/local.py` with this content:

```python
"""
config/settings/local.py
Local development settings — uses SQLite, no Redis, no S3.
Everything works out of the box with zero external services.
"""

from .base import *  # noqa

DEBUG = True

ALLOWED_HOSTS = ["*"]

# ── SQLite (no PostgreSQL needed locally) ─────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# ── No Redis needed — Celery runs tasks synchronously ─────────────────────────
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# ── Cache in memory ───────────────────────────────────────────────────────────
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# ── Media files stored locally ────────────────────────────────────────────────
DEFAULT_FILE_STORAGE = "django.core.files.storage.FileSystemStorage"
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"

# ── Email prints to terminal (no SMTP needed) ─────────────────────────────────
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# ── OTP prints to terminal (no Twilio needed) ─────────────────────────────────
# OTPs will appear in your terminal when you register/login
OTP_RESEND_COOLDOWN_SECONDS = 0   # No cooldown in local dev

# ── Disable throttling locally ────────────────────────────────────────────────
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []

# ── CORS: allow local Next.js and Expo ───────────────────────────────────────
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8081",
    "http://127.0.0.1:8081",
]
CORS_ALLOW_ALL_ORIGINS = True   # Open for local dev only

# ── Disable Silk profiler (not needed locally unless debugging) ───────────────
INSTALLED_APPS = [app for app in INSTALLED_APPS if app != "silk"]
MIDDLEWARE = [m for m in MIDDLEWARE if "silk" not in m]
```

> **Copy this exactly** — save it as `backend/config/settings/local.py`

### 2e. Run database migrations

```bash
cd backend

# Make sure venv is still activated
source venv/bin/activate   # macOS/Linux
# or: venv\Scripts\activate  (Windows)

# Run migrations (creates db.sqlite3 automatically)
python manage.py migrate

# You should see output like:
# Applying accounts.0001_initial... OK
# Applying farmers.0001_initial... OK
# ... (many lines)
```

### 2f. Create a superuser (admin account)

```bash
python manage.py createsuperuser
```

You will be prompted:
```
Email: admin@proagromark.local
Phone: +263771000000
First name: Admin
Last name: User
Password: (choose any password)
```

### 2g. Seed initial data

```bash
python manage.py shell -c "
from apps.advisory.tasks import seed_default_tips
from apps.admin_panel.tasks import seed_platform_config
seed_default_tips()
seed_platform_config()
print('Done — advisory tips and platform config seeded.')
"
```

### 2h. Start the Django development server

```bash
python manage.py runserver
```

You should see:
```
Django version 4.2.13, using settings 'config.settings.local'
Starting development server at http://127.0.0.1:8000/
Quit the server with CONTROL-C.
```

**Test it works:**
- Open http://localhost:8000/api/docs/ — you should see the Swagger API docs
- Open http://localhost:8000/admin/ — login with the superuser you created
- Open http://localhost:8000/api/health/ — should return `{"status": "healthy"}`

> **Keep this terminal open.** Open a new terminal for the next steps.

---

## Step 3 — Web Frontend Setup (Next.js)

Open a **new terminal window**.

```bash
# Go to the web folder
cd proagromark/web

# Install Node.js dependencies
npm install

# This takes 1–3 minutes on first run
```

### 3a. Create the web environment file

```bash
# Inside the web/ folder
cp .env.example .env.local 2>/dev/null || true
```

Create (or edit) `web/.env.local` with this content:

```bash
# web/.env.local
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_APP_URL=http://localhost:3000
```

### 3b. Start the Next.js development server

```bash
npm run dev
```

You should see:
```
▲ Next.js 14.2.3
- Local:   http://localhost:3000
- Network: http://192.168.x.x:3000

✓ Ready in 2.5s
```

**Test it works:**
- Open http://localhost:3000 — you should see the Proagromark login page
- Register a new account (FARMER, CUSTOMER, or DRIVER)
- You will get an OTP code — **check your Django terminal** (the one running
  `runserver`) — the OTP will be printed there since email/SMS is disabled locally

> **Keep this terminal open.** Open another terminal for the mobile app.

---

## Step 4 — Mobile App Setup (Expo / React Native)

Open a **new terminal window**.

```bash
# Go to the mobile folder
cd proagromark/mobile

# Install Node.js dependencies
npm install
```

### 4a. Create the mobile environment file

Create `mobile/.env` with this content:

```bash
# mobile/.env
EXPO_PUBLIC_API_BASE_URL=http://YOUR_LOCAL_IP:8000
```

> **Important:** Replace `YOUR_LOCAL_IP` with your computer's actual local
> network IP address (NOT localhost). This is needed so your phone can reach
> your computer.
>
> **Find your local IP:**
> - macOS: `ifconfig | grep "inet " | grep -v 127.0.0.1`
> - Linux: `hostname -I | awk '{print $1}'`
> - Windows: `ipconfig` → look for "IPv4 Address" under your WiFi adapter
>
> Example: if your IP is `192.168.1.45`, set:
> `EXPO_PUBLIC_API_BASE_URL=http://192.168.1.45:8000`

### 4b. Start the Expo development server

```bash
npx expo start
```

You will see a QR code in the terminal:

```
Metro waiting on exp://192.168.1.45:8081
› Scan the QR code above with Expo Go (Android) or the Camera app (iOS)

› Press a │ open Android
› Press i │ open iOS simulator
› Press w │ open web
```

### 4c. Run on your device or simulator

**Option A — Physical phone (easiest):**
1. Install **Expo Go** from App Store (iPhone) or Play Store (Android)
2. Make sure your phone is on the **same WiFi network** as your computer
3. Scan the QR code shown in the terminal
4. The app opens on your phone

**Option B — iOS Simulator (macOS only):**
```bash
# Make sure Xcode is installed, then press 'i' in the Expo terminal
# OR run:
npx expo start --ios
```

**Option C — Android Emulator:**
```bash
# Make sure Android Studio + an AVD emulator is installed, then press 'a'
# OR run:
npx expo start --android
```

**Option D — Web browser (quickest test):**
```bash
npx expo start --web
# Opens at http://localhost:8081
```

> **Note:** The mobile app connects to your local Django backend. Make sure
> the Django server is running on port 8000 before testing the mobile app.

---

## Step 5 — Test the Full System

With all three servers running, test the complete flow:

### Register and login (Web)
1. Go to http://localhost:3000/auth/register
2. Fill in the form — choose **CUSTOMER** role
3. Submit — check the **Django terminal** for your OTP code
4. Enter the OTP on the verify screen
5. You should land on the marketplace at http://localhost:3000/shop

### Register a Farmer (Web)
1. Open http://localhost:3000/auth/register in an incognito window
2. Register with a different email — choose **FARMER** role
3. Verify OTP (check Django terminal)
4. You should land on the farmer dashboard

### Create a product listing
1. Logged in as farmer → go to http://localhost:3000/dashboard
2. You will see a KYC banner — click "Upload KYC Documents"
3. Upload any file as a placeholder document
4. In Django Admin (http://localhost:8000/admin/) → Farmers → Farmer profiles
5. Find your farmer → set **KYC status** to `APPROVED` → Save
6. Go back to dashboard → Add New Product → fill the form → Publish

### Place an order
1. Switch to the customer account
2. Browse the shop → add a product to cart → checkout
3. On the payment page, select **Cash** (no real payment gateway needed locally)
4. Order will be created — check the farmer account to see it in Dashboard → Orders

### Django Admin (full control panel)
- URL: http://localhost:8000/admin/
- Login with superuser credentials
- Full access to all models: users, orders, payments, deliveries, etc.

---

## All Commands — Quick Reference

### Backend (run from `backend/` with venv activated)

```bash
# Start server
python manage.py runserver

# Apply new migrations after code changes
python manage.py migrate

# Create a new superuser
python manage.py createsuperuser

# Open Django interactive shell
python manage.py shell

# Seed advisory tips and config
python manage.py shell -c "
from apps.advisory.tasks import seed_default_tips
from apps.admin_panel.tasks import seed_platform_config
seed_default_tips()
seed_platform_config()
"

# Run all backend tests
pytest

# Run tests for a specific app
pytest apps/orders/
pytest apps/accounts/

# Check for any Django configuration errors
python manage.py check

# Reset the database (start fresh)
rm db.sqlite3
python manage.py migrate
```

### Web Frontend (run from `web/`)

```bash
# Start development server
npm run dev                # http://localhost:3000

# Check for TypeScript errors
npm run type-check

# Run linter
npm run lint

# Run tests
npm test

# Build for production (to test the production build locally)
npm run build
npm run start              # serves the production build at :3000
```

### Mobile (run from `mobile/`)

```bash
# Start Expo development server
npx expo start             # shows QR code

# Start and open specific platform directly
npx expo start --ios       # iOS simulator (macOS only)
npx expo start --android   # Android emulator
npx expo start --web       # Web browser at http://localhost:8081

# Clear Expo cache (if you see strange errors)
npx expo start --clear

# Check for TypeScript errors
npx tsc --noEmit
```

---

## Troubleshooting

### "Module not found" or import errors (Backend)
```bash
# Make sure your virtual environment is activated
source venv/bin/activate    # macOS/Linux
venv\Scripts\activate       # Windows

# Reinstall dependencies
pip install -r requirements/development.txt
```

### "Port already in use" (Backend)
```bash
# Run on a different port
python manage.py runserver 8001

# Or find and kill what's using port 8000
lsof -i :8000              # macOS/Linux
netstat -ano | findstr 8000  # Windows
```

### "Port already in use" (Web)
```bash
# Next.js will automatically try port 3001, 3002, etc.
# Or specify a port:
npm run dev -- --port 3001
```

### Mobile app can't connect to backend
- Make sure your phone and computer are on the **same WiFi network**
- Check that `EXPO_PUBLIC_API_BASE_URL` in `mobile/.env` uses your machine's
  **local IP address** (e.g. `192.168.1.45`), not `localhost`
- Make sure the Django server is running and accessible:
  ```bash
  curl http://192.168.1.45:8000/api/health/
  ```
- If on macOS, check System Preferences → Security → Firewall and allow
  incoming connections on port 8000

### OTP not working
- OTPs are printed to the Django terminal (no real SMS is sent locally)
- Look for a line like: `[OTP] Code for +263771000001: 482916`
- OTP expires in 10 minutes

### SQLite migration errors
```bash
# Delete and recreate the database
cd backend
rm -f db.sqlite3
python manage.py migrate
python manage.py createsuperuser
```

### Next.js build errors
```bash
cd web
rm -rf .next node_modules
npm install
npm run dev
```

### Expo / Metro bundler errors
```bash
cd mobile
rm -rf node_modules .expo
npm install
npx expo start --clear
```

---

## Folder Structure Overview (for your reference)

```
proagromark/
├── backend/          ← Django API (Python)
│   ├── venv/         ← Your virtual environment (created locally)
│   ├── db.sqlite3    ← Your local database (created after migrate)
│   ├── manage.py     ← Django management commands
│   ├── config/
│   │   └── settings/
│   │       └── local.py  ← The SQLite settings file you created
│   └── apps/         ← All 11 Django application modules
│
├── web/              ← Next.js Web App
│   ├── .env.local    ← Your local web environment file
│   └── src/
│
├── mobile/           ← Expo React Native App
│   ├── .env          ← Your local mobile environment file
│   └── src/
│
└── deploy/           ← Production deployment files (ignore for now)
```

---

## What Requires Real Credentials (Optional Locally)

The following features are **disabled or simulated** locally and work fine
without real accounts:

| Feature | Local behaviour | To enable |
|---------|----------------|-----------|
| SMS / OTP delivery | OTP printed to terminal | Add Twilio credentials to `.env` |
| WhatsApp notifications | Skipped silently | Add Twilio credentials to `.env` |
| Push notifications | Skipped silently | Add Firebase credentials |
| File uploads to S3 | Saved to `backend/media/` folder | Add AWS credentials to `.env` |
| Paynow payments | Use "Cash" payment method | Add Paynow sandbox credentials |
| AI Advisory (Claude) | Falls back to rule engine | Add `ANTHROPIC_API_KEY` to `.env` |

All core flows — registration, login, product listing, ordering, and delivery
tracking — work completely locally without any of the above.

---

## Ready to Deploy to Production?

Once you have tested everything locally and are satisfied, refer to the
deployment section in `FINAL_DELIVERY.md` for the full production deployment
guide using Docker, Nginx, and PostgreSQL.

```bash
# Quick reminder of production deploy command
cp .env.prod.example .env.prod
# Fill in all values in .env.prod
./deploy/scripts/deploy.sh v1.0.0
```

---

*Proagromark — Zimbabwe Agricultural Marketplace*
*Built with Django 4.2 · Next.js 14 · Expo 51 · React Native 0.74*
