"""Minimal checkout load test. Start with low user counts on a laptop."""

from locust import HttpUser, between, task

ORDER = {
    "items": [{"product_id": 1, "quantity": 2}, {"product_id": 5, "quantity": 1}],
    "customer": {
        "name": "Load Test",
        "email": "loadtest@example.com",
        "address": "1 Test Street",
        "city": "Cairo",
    },
}


class CheckoutUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def create_checkout(self) -> None:
        self.client.post(
            "/checkout",
            json=ORDER,
            name="POST /checkout",
        )
