from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import json
import os

app = Flask(__name__)
CORS(app)

# Stockage en mémoire (persiste tant que le serveur tourne)
trades = []
account = {
    "initial": 500.0,
    "balance": 500.0,
    "pnl_percent": 0.0,
    "total_trades": 0,
    "winning_trades": 0,
    "losing_trades": 0,
    "open_positions": []
}

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "CryptoDesk webhook server running"})

@app.route("/webhook", methods=["POST"])
def webhook():
    try:
        data = request.get_json(force=True)
        action = data.get("action", "").upper()
        ticker = data.get("ticker", "")
        price  = float(data.get("price", 0))
        sl     = float(data.get("sl", 0))
        tp1    = float(data.get("tp1", 0))
        tp2    = float(data.get("tp2", 0))
        time   = data.get("time", datetime.utcnow().isoformat())

        trade = {
            "id":     len(trades) + 1,
            "action": action,
            "ticker": ticker,
            "price":  price,
            "sl":     sl,
            "tp1":    tp1,
            "tp2":    tp2,
            "time":   time,
            "status": "open",
            "pnl":    0.0
        }

        trades.append(trade)
        account["total_trades"] += 1

        # Ajoute aux positions ouvertes
        account["open_positions"].append({
            "id":     trade["id"],
            "action": action,
            "ticker": ticker,
            "price":  price,
            "sl":     sl,
            "tp1":    tp1,
            "tp2":    tp2,
            "time":   time
        })

        print(f"[{datetime.utcnow()}] {action} {ticker} @ {price} | SL: {sl} | TP1: {tp1} | TP2: {tp2}")
        return jsonify({"status": "ok", "trade_id": trade["id"]}), 200

    except Exception as e:
        print(f"Erreur webhook: {e}")
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route("/data", methods=["GET"])
def get_data():
    # Endpoint lu par le dashboard toutes les 30s
    return jsonify({
        "account":  account,
        "trades":   trades[-50:],  # 50 derniers trades
        "last_update": datetime.utcnow().isoformat()
    })

@app.route("/close", methods=["POST"])
def close_trade():
    # Appelé manuellement ou par un futur webhook de clôture
    try:
        data     = request.get_json(force=True)
        trade_id = int(data.get("id"))
        exit_price = float(data.get("exit_price", 0))
        result   = data.get("result", "manual")  # "tp1", "tp2", "sl", "manual"

        trade = next((t for t in trades if t["id"] == trade_id), None)
        if not trade:
            return jsonify({"status": "error", "message": "Trade not found"}), 404

        # Calcul PNL simplifié (position = 10% du capital)
        position_size = account["balance"] * 0.10
        if trade["action"] == "BUY":
            pnl = (exit_price - trade["price"]) / trade["price"] * position_size
        else:
            pnl = (trade["price"] - exit_price) / trade["price"] * position_size

        trade["status"]     = "closed"
        trade["exit_price"] = exit_price
        trade["result"]     = result
        trade["pnl"]        = round(pnl, 2)

        account["balance"] += pnl
        account["pnl_percent"] = round((account["balance"] - account["initial"]) / account["initial"] * 100, 2)

        if pnl >= 0:
            account["winning_trades"] += 1
        else:
            account["losing_trades"] += 1

        # Retire des positions ouvertes
        account["open_positions"] = [p for p in account["open_positions"] if p["id"] != trade_id]

        return jsonify({"status": "ok", "pnl": trade["pnl"], "balance": account["balance"]}), 200

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route("/reset", methods=["POST"])
def reset():
    # Remet le compte à zéro (utile pour recommencer)
    global trades, account
    trades = []
    account = {
        "initial": 500.0,
        "balance": 500.0,
        "pnl_percent": 0.0,
        "total_trades": 0,
        "winning_trades": 0,
        "losing_trades": 0,
        "open_positions": []
    }
    return jsonify({"status": "reset ok"}), 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
