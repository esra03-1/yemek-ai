import base64
import hmac
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import checkout
from webapp import app


class CheckoutTest(unittest.TestCase):
    def test_tray(self):
        client = app.test_client()
        with tempfile.TemporaryDirectory() as tmp, patch.object(checkout, "DB", Path(tmp)/"test.db"), patch("webapp.UPLOAD_FOLDER", tmp):
            sample = client.get("/example.jpg")
            with sample:
                image = sample.data
            result = client.post("/analyze", data={"images": (io.BytesIO(image), "test.jpg")}).get_json()
            self.assertEqual(result["total"], 455)
            path = result["checkout_url"]
            with patch.object(checkout, "READY", False):
                self.assertIn("455,00 TL", client.get(path).text)
                demo = client.post(path, data={"demo":"1"}, follow_redirects=True)
                self.assertIn("Prova tamamlandı", demo.text)
                self.assertNotIn("onaylandı", demo.text)
            self.assertEqual(client.post("/complete").status_code, 404)

    def test_callback(self):
        client = app.test_client()
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(checkout, DB=Path(tmp)/"test.db",
                READY=True, KEY="testkey", MID="123", SALT="salt", BASE="https://example.org"), patch("checkout.requests.post") as post:
            post.return_value.json.return_value = {"status":"success","token":"example"}
            with app.test_request_context():
                path = checkout.create_order([{"display_name":"Salata", "price":45}])
            form = dict(user_name="Test Test", user_phone="5555555555", user_address="Test",
                        email="test@example.org", amount="1")
            with patch.dict("os.environ", {"PAYTR_TEST_IP":"8.8.8.8"}):
                self.assertIn("paytriframe", client.post(path, data=form).text)
            data = post.call_args.kwargs["data"]
            self.assertEqual(data["payment_amount"], "4500")
            self.assertEqual(data["test_mode"], "1")
            self.assertIn("bekleniyor", client.get(path).text)
            oid = data["merchant_oid"]
            def notify(status, amount):
                msg = (oid+"salt"+status+amount).encode()
                signature = base64.b64encode(hmac.digest(b"testkey",msg,"sha256")).decode()
                return client.post("/paytr/callback",data=dict(merchant_oid=oid,status=status,
                                   total_amount=amount,hash=signature))
            self.assertEqual(client.post("/paytr/callback",data=dict(merchant_oid=oid,
                status="success",total_amount="4500",hash="invalid")).status_code,403)
            self.assertEqual(notify("success","1").status_code,400)
            self.assertIn("bekleniyor", client.get(path).text)
            for status in ["success","success","failed"]:
                self.assertEqual(notify(status,"4500").data,b"OK")
            self.assertIn("onaylandı", client.get(path).text)
