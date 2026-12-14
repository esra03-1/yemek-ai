import base64
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

import requests
from flask import Blueprint, abort, redirect, render_template, request, url_for

bp = Blueprint("checkout", __name__)
DB = Path(__file__).with_name("orders.db")
MID = os.getenv("PAYTR_MERCHANT_ID", "")
KEY = os.getenv("PAYTR_MERCHANT_KEY", "")
SALT = os.getenv("PAYTR_MERCHANT_SALT", "")
BASE = os.getenv("PAYTR_PUBLIC_URL", "").rstrip("/")
READY = bool(MID and KEY and SALT and BASE.startswith("https://"))


def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def create_order(foods):
    if not foods or any(f["price"] <= 0 for f in foods):
        return None
    ref = secrets.token_hex(24)
    basket = [[f["display_name"], format(f["price"], ".2f"), 1] for f in foods]
    amount = sum(round(f["price"] * 100) for f in foods)
    with closing(db()) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS orders (
            ref TEXT PRIMARY KEY, oid TEXT UNIQUE, basket TEXT, amount INTEGER,
            state TEXT, created INTEGER DEFAULT (unixepoch()))""")
        con.execute("INSERT INTO orders(ref,basket,amount,state) VALUES(?,?,?,?)",
                    (ref, json.dumps(basket), amount, "new"))
    return url_for("checkout.payment", ref=ref)


def sign(message):
    return base64.b64encode(hmac.digest(KEY.encode(), message.encode(), hashlib.sha256)).decode()


def token_for(order, oid):
    ip = ipaddress.ip_address(os.getenv("PAYTR_TEST_IP") or request.remote_addr)
    if not ip.is_global:
        raise ValueError("External IP required")
    fields = {k: request.form.get(k, "").strip() for k in
              ("email", "user_name", "user_phone", "user_address")}
    if any(not v or len(v) > limit for v, limit in zip(fields.values(), (100, 60, 20, 400))):
        raise ValueError("Invalid customer")
    if not fields["email"].isascii() or "@" not in fields["email"]:
        raise ValueError("Invalid email")
    basket = base64.b64encode(order["basket"].encode()).decode()
    back = BASE + url_for("checkout.payment", ref=order["ref"])
    payload = dict(merchant_id=MID, user_ip=str(ip), merchant_oid=oid,
                   payment_amount=str(order["amount"]), user_basket=basket,
                   no_installment="1", max_installment="0", currency="TL",
                   test_mode="1", merchant_ok_url=back, merchant_fail_url=back,
                   lang="tr", **fields)
    payload["paytr_token"] = sign(MID + str(ip) + oid + fields["email"] +
                                  str(order["amount"]) + basket + "10TL1" + SALT)
    response = requests.post("https://www.paytr.com/odeme/api/get-token",
                             data=payload, timeout=15, allow_redirects=False)
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict) or result.get("status") != "success" or not result.get("token"):
        raise ValueError("Token unavailable")
    return result["token"]


@bp.route("/payment/<ref>", methods=["GET", "POST"])
def payment(ref):
    with closing(db()) as con:
        order = con.execute("SELECT * FROM orders WHERE ref=?", (ref,)).fetchone()
        if not order:
            abort(404)
        state = order["state"]
        token = error = None
        if request.method == "POST" and state == "new":
            if not READY:
                if request.form.get("demo") != "1":
                    abort(400)
                with con:
                    con.execute("UPDATE orders SET state='demo' WHERE ref=? AND state='new'", (ref,))
                return redirect(request.path, 303)
            oid = secrets.token_hex(16)
            with con:
                changed = con.execute("""UPDATE orders SET state='pending',oid=?
                    WHERE ref=? AND state='new' AND created > unixepoch()-1800""", (oid, ref))
            if not changed.rowcount:
                return redirect(request.path, 303)
            try:
                token = token_for(order, oid)
                state = "frame"
            except (requests.RequestException, ValueError):
                with con:
                    con.execute("UPDATE orders SET state='new',oid=NULL WHERE oid=? AND state='pending'", (oid,))
                error = "PayTR formu açılamadı. İletişim bilgilerini ve test bağlantısını kontrol edin."
        if state == "new" and con.execute("SELECT unixepoch() - ?", (order["created"],)).fetchone()[0] >= 1800:
            state = "expired"
        page = render_template("payment.html", state=state, ready=READY, token=token,
                               error=error, items=json.loads(order["basket"]), amount=order["amount"])
        return page, 200, {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


@bp.post("/paytr/callback")
def callback():
    if not READY:
        abort(403)
    data = request.form
    oid, status, total = data["merchant_oid"], data["status"], data["total_amount"]
    expected = sign(oid + SALT + status + total)
    if not hmac.compare_digest(expected.encode(), data["hash"].encode()):
        abort(403)
    if status not in ("success", "failed"):
        abort(400)
    with closing(db()) as con, con:
        order = con.execute("SELECT amount FROM orders WHERE oid=?", (oid,)).fetchone()
        if not order or (status == "success" and total != str(order["amount"])):
            abort(400)
        con.execute("UPDATE orders SET state=? WHERE oid=? AND state='pending'", (status, oid))
    return "OK", 200, {"Content-Type": "text/plain"}
