# IBKR API Setup (Paper) — Checklist

This is the minimum to run IBKR API orders from a computer.

## Option A (recommended): IB Gateway + TWS API (for ib_insync)

1) Install **IB Gateway** (or TWS). Use the official installer from Interactive Brokers.
2) Login to **Paper Trading**.
3) Enable API:
   - Settings → API → **Enable ActiveX and Socket Clients**
   - Set **Socket port**:
     - Paper: usually `7497`
     - Live: usually `7496`
   - Set **Trusted IPs**: `127.0.0.1` (at minimum)
   - Disable "Read-Only" mode
4) Keep IB Gateway running during tests.

### Connectivity test (to be added)
We will add a script that connects via ib_insync and prints account summary.

## Security notes
- Never paste account credentials into chat.
- Prefer environment variables or 1Password CLI for local secrets.
- Always start with paper until risk limits + kill switch are proven.
