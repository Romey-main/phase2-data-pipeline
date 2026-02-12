# Unified Wallet App + Data Pipeline

This repository includes:
1. **AI Trading Data Pipeline**
2. **Unified Wallet App** (section-based app UI)

## Run Wallet App

```bash
pip install -r requirements.txt
python wallet_app.py
```

Open `http://localhost:5000`.

## App Sections

- **Identity & Vehicle**
  - License submit flow with license picture + selfie
  - Verification status for submitted licenses
  - Insurance policies
  - Vehicle registrations
- **Medical Bills**
  - Medical bill storage
- **Payments**
  - Debit cards
  - Credit cards
- **Crypto + Market**
  - Crypto wallets
  - Stock market watcher (price, +/- move, and % change)


## Quick UI Walkthrough

1. Open the app and click each left-tab section:
   - Identity & Vehicle
   - Medical Bills
   - Payments
   - Crypto + Market
2. Submit one form in each section to validate data persistence.
3. In Crypto + Market, click **Refresh Market** to update stock moves (+/− and percent change).

## API Endpoints

- `GET /api/licenses`
- `POST /api/licenses`
- `POST /api/licenses/<license_id>/verify`
- `GET /api/insurance`
- `POST /api/insurance`
- `GET /api/registrations`
- `POST /api/registrations`
- `GET /api/medical-bills`
- `POST /api/medical-bills`
- `PATCH /api/medical-bills/<bill_id>/pay`
- `GET /api/cards/debit`
- `POST /api/cards/debit`
- `GET /api/cards/credit`
- `POST /api/cards/credit`
- `GET /api/crypto-wallets`
- `POST /api/crypto-wallets`
- `POST /api/crypto-wallets/<wallet_id>/transfer`
- `GET /api/crypto-wallets/<wallet_id>/transactions`
- `GET /api/market-watcher`

## Run Pipeline

```bash
python run_pipeline.py
```
