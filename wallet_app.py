from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import yfinance as yf

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "wallet.db"
WEB_DIR = BASE_DIR / "web"

DEFAULT_IMG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9WnPZX8AAAAASUVORK5CYII="


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS licenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                license_number TEXT NOT NULL UNIQUE,
                issuer TEXT NOT NULL,
                expiry_date TEXT NOT NULL,
                category TEXT DEFAULT 'Driver License',
                license_image TEXT,
                selfie_image TEXT,
                verified INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS insurance_policies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                holder_name TEXT NOT NULL,
                policy_type TEXT NOT NULL,
                provider TEXT NOT NULL,
                policy_number TEXT NOT NULL UNIQUE,
                expiry_date TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS vehicle_registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_name TEXT NOT NULL,
                vehicle_make_model TEXT NOT NULL,
                plate_number TEXT NOT NULL,
                registration_number TEXT NOT NULL UNIQUE,
                expiry_date TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS medical_bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider TEXT NOT NULL,
                patient_name TEXT NOT NULL,
                amount_due REAL NOT NULL,
                due_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
            );

            CREATE TABLE IF NOT EXISTS crypto_wallets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wallet_name TEXT NOT NULL,
                network TEXT NOT NULL,
                address TEXT NOT NULL UNIQUE,
                balance REAL NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS crypto_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wallet_id INTEGER NOT NULL,
                tx_type TEXT NOT NULL,
                amount REAL NOT NULL,
                counterparty TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(wallet_id) REFERENCES crypto_wallets(id)
            );

            CREATE TABLE IF NOT EXISTS bank_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_type TEXT NOT NULL CHECK(card_type IN ('debit', 'credit')),
                cardholder_name TEXT NOT NULL,
                issuer TEXT NOT NULL,
                network TEXT NOT NULL,
                last4 TEXT NOT NULL,
                expiry_month INTEGER NOT NULL,
                expiry_year INTEGER NOT NULL,
                billing_currency TEXT NOT NULL DEFAULT 'USD'
            );
            """
        )

        existing_cols = [r[1] for r in db.execute("PRAGMA table_info(licenses)").fetchall()]
        if "license_image" not in existing_cols:
            db.execute("ALTER TABLE licenses ADD COLUMN license_image TEXT")
        if "selfie_image" not in existing_cols:
            db.execute("ALTER TABLE licenses ADD COLUMN selfie_image TEXT")
        if "verified" not in existing_cols:
            db.execute("ALTER TABLE licenses ADD COLUMN verified INTEGER NOT NULL DEFAULT 0")

        has_seed = db.execute("SELECT COUNT(*) FROM licenses").fetchone()[0] > 0
        if not has_seed:
            db.execute(
                """INSERT INTO licenses
                (full_name, license_number, issuer, expiry_date, category, license_image, selfie_image, verified)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    "Jordan Avery",
                    "D-483-22-9217",
                    "California DMV",
                    "2029-07-18",
                    "Driver License",
                    DEFAULT_IMG,
                    DEFAULT_IMG,
                    1,
                ),
            )
            db.execute(
                "INSERT INTO insurance_policies (holder_name, policy_type, provider, policy_number, expiry_date) VALUES (?, ?, ?, ?, ?)",
                ("Jordan Avery", "Auto", "Blue Shield", "POL-932-1128", "2027-02-20"),
            )
            db.execute(
                "INSERT INTO vehicle_registrations (owner_name, vehicle_make_model, plate_number, registration_number, expiry_date) VALUES (?, ?, ?, ?, ?)",
                ("Jordan Avery", "Tesla Model 3", "8XYZ219", "REG-55-8832", "2027-05-01"),
            )
            db.execute(
                "INSERT INTO medical_bills (provider, patient_name, amount_due, due_date, status) VALUES (?, ?, ?, ?, ?)",
                ("Mercy General Hospital", "Jordan Avery", 329.40, "2026-03-15", "pending"),
            )
            db.execute(
                "INSERT INTO crypto_wallets (wallet_name, network, address, balance) VALUES (?, ?, ?, ?)",
                ("Main Wallet", "Ethereum", "0x742d35Cc6634C0532925a3b844Bc454e4438f44e", 2.375),
            )
            db.execute(
                "INSERT INTO bank_cards (card_type, cardholder_name, issuer, network, last4, expiry_month, expiry_year, billing_currency) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("debit", "Jordan Avery", "Chase", "Visa", "1138", 12, 2028, "USD"),
            )
            db.execute(
                "INSERT INTO bank_cards (card_type, cardholder_name, issuer, network, last4, expiry_month, expiry_year, billing_currency) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("credit", "Jordan Avery", "Amex", "Amex", "7771", 7, 2029, "USD"),
            )


def market_snapshot(symbols: list[str]) -> list[dict]:
    moves = []
    for symbol in symbols:
        try:
            hist = yf.Ticker(symbol).history(period="2d")
            if hist.empty or len(hist.index) < 1:
                raise ValueError("no data")
            latest = float(hist["Close"].iloc[-1])
            prev = float(hist["Close"].iloc[-2]) if len(hist.index) > 1 else latest
            change = latest - prev
            pct = (change / prev * 100.0) if prev else 0.0
            moves.append({
                "symbol": symbol,
                "price": round(latest, 2),
                "change": round(change, 2),
                "percent_change": round(pct, 2),
            })
        except Exception:
            base = random.uniform(50, 300)
            change = random.uniform(-5, 5)
            pct = (change / base) * 100
            moves.append(
                {
                    "symbol": symbol,
                    "price": round(base, 2),
                    "change": round(change, 2),
                    "percent_change": round(pct, 2),
                    "source": "fallback",
                }
            )
    return moves


class WalletHandler(BaseHTTPRequestHandler):
    server_version = "UnifiedWallet/3.0"

    def db(self) -> sqlite3.Connection:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def send_json(self, obj: object, status: int = 200) -> None:
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def parse_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode() or "{}")

    @staticmethod
    def missing_fields(payload: dict, required: list[str]) -> list[str]:
        return [k for k in required if payload.get(k) in (None, "")]

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            return self.send_file(WEB_DIR / "index.html", "text/html; charset=utf-8")
        if path == "/style.css":
            return self.send_file(WEB_DIR / "style.css", "text/css; charset=utf-8")

        with self.db() as db:
            if path == "/api/licenses":
                rows = [dict(r) for r in db.execute("SELECT * FROM licenses ORDER BY id DESC").fetchall()]
                return self.send_json(rows)
            if path == "/api/insurance":
                rows = [dict(r) for r in db.execute("SELECT * FROM insurance_policies ORDER BY id DESC").fetchall()]
                return self.send_json(rows)
            if path == "/api/registrations":
                rows = [dict(r) for r in db.execute("SELECT * FROM vehicle_registrations ORDER BY id DESC").fetchall()]
                return self.send_json(rows)
            if path == "/api/medical-bills":
                rows = [dict(r) for r in db.execute("SELECT * FROM medical_bills ORDER BY due_date").fetchall()]
                return self.send_json(rows)
            if path == "/api/crypto-wallets":
                rows = [dict(r) for r in db.execute("SELECT * FROM crypto_wallets ORDER BY id DESC").fetchall()]
                return self.send_json(rows)
            if path == "/api/cards/debit":
                rows = [dict(r) for r in db.execute("SELECT * FROM bank_cards WHERE card_type = 'debit' ORDER BY id DESC").fetchall()]
                return self.send_json(rows)
            if path == "/api/cards/credit":
                rows = [dict(r) for r in db.execute("SELECT * FROM bank_cards WHERE card_type = 'credit' ORDER BY id DESC").fetchall()]
                return self.send_json(rows)
            if path.startswith("/api/crypto-wallets/") and path.endswith("/transactions"):
                wallet_id = int(path.split("/")[3])
                rows = [
                    dict(r)
                    for r in db.execute(
                        "SELECT * FROM crypto_transactions WHERE wallet_id = ? ORDER BY created_at DESC", (wallet_id,)
                    ).fetchall()
                ]
                return self.send_json(rows)

        if path == "/api/market-watcher":
            symbols = ["AAPL", "MSFT", "TSLA", "NVDA", "SPY"]
            return self.send_json(market_snapshot(symbols))

        self.send_error(404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        payload = self.parse_json()

        if path == "/api/licenses":
            required = ["full_name", "license_number", "issuer", "expiry_date", "license_image", "selfie_image"]
            missing = self.missing_fields(payload, required)
            if missing:
                return self.send_json({"error": f"Missing fields: {', '.join(missing)}"}, 400)
            with self.db() as db:
                db.execute(
                    """INSERT INTO licenses
                    (full_name, license_number, issuer, expiry_date, category, license_image, selfie_image, verified)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        payload["full_name"],
                        payload["license_number"],
                        payload["issuer"],
                        payload["expiry_date"],
                        payload.get("category", "Driver License"),
                        payload["license_image"],
                        payload["selfie_image"],
                        1,
                    ),
                )
            return self.send_json({"ok": True, "verified": True}, 201)

        if path.startswith("/api/licenses/") and path.endswith("/verify"):
            license_id = int(path.split("/")[3])
            with self.db() as db:
                row = db.execute("SELECT license_image, selfie_image FROM licenses WHERE id = ?", (license_id,)).fetchone()
                if row is None:
                    return self.send_json({"error": "License not found"}, 404)
                verified = int(bool(row["license_image"]) and bool(row["selfie_image"]))
                db.execute("UPDATE licenses SET verified = ? WHERE id = ?", (verified, license_id))
            return self.send_json({"ok": True, "verified": bool(verified)})

        if path == "/api/insurance":
            required = ["holder_name", "policy_type", "provider", "policy_number", "expiry_date"]
            missing = self.missing_fields(payload, required)
            if missing:
                return self.send_json({"error": f"Missing fields: {', '.join(missing)}"}, 400)
            with self.db() as db:
                db.execute(
                    "INSERT INTO insurance_policies (holder_name, policy_type, provider, policy_number, expiry_date) VALUES (?, ?, ?, ?, ?)",
                    (payload["holder_name"], payload["policy_type"], payload["provider"], payload["policy_number"], payload["expiry_date"]),
                )
            return self.send_json({"ok": True}, 201)

        if path == "/api/registrations":
            required = ["owner_name", "vehicle_make_model", "plate_number", "registration_number", "expiry_date"]
            missing = self.missing_fields(payload, required)
            if missing:
                return self.send_json({"error": f"Missing fields: {', '.join(missing)}"}, 400)
            with self.db() as db:
                db.execute(
                    "INSERT INTO vehicle_registrations (owner_name, vehicle_make_model, plate_number, registration_number, expiry_date) VALUES (?, ?, ?, ?, ?)",
                    (payload["owner_name"], payload["vehicle_make_model"], payload["plate_number"], payload["registration_number"], payload["expiry_date"]),
                )
            return self.send_json({"ok": True}, 201)

        if path == "/api/medical-bills":
            required = ["provider", "patient_name", "amount_due", "due_date"]
            missing = self.missing_fields(payload, required)
            if missing:
                return self.send_json({"error": f"Missing fields: {', '.join(missing)}"}, 400)
            with self.db() as db:
                db.execute(
                    "INSERT INTO medical_bills (provider, patient_name, amount_due, due_date, status) VALUES (?, ?, ?, ?, ?)",
                    (payload["provider"], payload["patient_name"], float(payload["amount_due"]), payload["due_date"], payload.get("status", "pending")),
                )
            return self.send_json({"ok": True}, 201)

        if path == "/api/crypto-wallets":
            required = ["wallet_name", "network", "address"]
            missing = self.missing_fields(payload, required)
            if missing:
                return self.send_json({"error": f"Missing fields: {', '.join(missing)}"}, 400)
            with self.db() as db:
                db.execute(
                    "INSERT INTO crypto_wallets (wallet_name, network, address, balance) VALUES (?, ?, ?, ?)",
                    (payload["wallet_name"], payload["network"], payload["address"], float(payload.get("balance", 0))),
                )
            return self.send_json({"ok": True}, 201)

        if path in ("/api/cards/debit", "/api/cards/credit"):
            required = ["cardholder_name", "issuer", "network", "last4", "expiry_month", "expiry_year"]
            missing = self.missing_fields(payload, required)
            if missing:
                return self.send_json({"error": f"Missing fields: {', '.join(missing)}"}, 400)
            card_type = "debit" if path.endswith("debit") else "credit"
            with self.db() as db:
                db.execute(
                    "INSERT INTO bank_cards (card_type, cardholder_name, issuer, network, last4, expiry_month, expiry_year, billing_currency) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (card_type, payload["cardholder_name"], payload["issuer"], payload["network"], str(payload["last4"])[-4:], int(payload["expiry_month"]), int(payload["expiry_year"]), payload.get("billing_currency", "USD")),
                )
            return self.send_json({"ok": True}, 201)

        if path.startswith("/api/crypto-wallets/") and path.endswith("/transfer"):
            wallet_id = int(path.split("/")[3])
            amount = float(payload.get("amount", 0))
            if amount <= 0:
                return self.send_json({"error": "Amount must be greater than zero."}, 400)
            with self.db() as db:
                wallet = db.execute("SELECT * FROM crypto_wallets WHERE id = ?", (wallet_id,)).fetchone()
                if wallet is None:
                    return self.send_json({"error": "Wallet not found."}, 404)
                if wallet["balance"] < amount:
                    return self.send_json({"error": "Insufficient balance."}, 400)
                db.execute("UPDATE crypto_wallets SET balance = balance - ? WHERE id = ?", (amount, wallet_id))
                db.execute(
                    "INSERT INTO crypto_transactions (wallet_id, tx_type, amount, counterparty, created_at) VALUES (?, 'send', ?, ?, ?)",
                    (wallet_id, amount, payload.get("to_address", "unknown"), datetime.utcnow().isoformat()),
                )
            return self.send_json({"ok": True})

        self.send_error(404)

    def do_PATCH(self) -> None:
        path = urlparse(self.path).path
        if path.startswith("/api/medical-bills/") and path.endswith("/pay"):
            bill_id = int(path.split("/")[3])
            with self.db() as db:
                db.execute("UPDATE medical_bills SET status = 'paid' WHERE id = ?", (bill_id,))
            return self.send_json({"ok": True})
        self.send_error(404)


if __name__ == "__main__":
    init_db()
    server = ThreadingHTTPServer(("0.0.0.0", 5000), WalletHandler)
    print("Unified Wallet running on http://0.0.0.0:5000")
    server.serve_forever()
