"""Load testing with Locust: locust -f tests/load/locustfile.py --host http://localhost:8000"""
import random
from locust import HttpUser, task, between


class FraudSenseUser(HttpUser):
    wait_time = between(0.1, 0.5)
    token = None

    def on_start(self):
        resp = self.client.post("/api/v1/auth/login", json={
            "email": "admin@fraudsense.zm",
            "password": "Admin@1234",
        })
        if resp.status_code == 200:
            self.token = resp.json()["access_token"]

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}"}

    def _zambian_phone(self):
        prefix = random.choice(["0977", "0966", "0955", "0776"])
        return prefix + "".join([str(random.randint(0, 9)) for _ in range(6)])

    @task(10)
    def score_transaction(self):
        self.client.post("/api/v1/transactions/score", headers=self._headers(), json={
            "amount": random.uniform(10, 5000),
            "currency": "ZMW",
            "sender_account": self._zambian_phone(),
            "receiver_account": self._zambian_phone(),
            "payment_method": "mobile_money",
            "provider": random.choice(["mtn", "airtel", "zamtel"]),
            "merchant_category": "mobile_money_transfer",
            "location_country": "ZM",
        })

    @task(5)
    def list_alerts(self):
        self.client.get("/api/v1/alerts?limit=20", headers=self._headers())

    @task(5)
    def dashboard_overview(self):
        self.client.get("/api/v1/dashboard/overview", headers=self._headers())

    @task(3)
    def list_transactions(self):
        self.client.get("/api/v1/transactions?limit=50", headers=self._headers())

    @task(2)
    def fraud_trend(self):
        self.client.get("/api/v1/dashboard/fraud-trend?days=7", headers=self._headers())

    @task(1)
    def list_cases(self):
        self.client.get("/api/v1/cases?limit=20", headers=self._headers())
