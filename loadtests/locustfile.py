"""Minimal checkout load test. Start with low user counts on a laptop."""

from locust import HttpUser, between, task


class CheckoutUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def create_checkout(self) -> None:
        self.client.post(
            "/checkout",
            json={"product_id": 1, "quantity": 1},
            name="POST /checkout",
        )
