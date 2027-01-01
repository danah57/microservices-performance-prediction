"""Checkout load test. Start with low traffic on a laptop.

Target RPS = 0: each user waits 0.1-0.5 s between orders (fixed number of users).
Target RPS > 0: the users share that rate and send orders at random times, like
independent customers. If all users are waiting for replies, the real rate drops
below the target, so always compare the two.
"""

import random
import time

import gevent
from locust import HttpUser, events, task

ORDER = {
    "items": [{"product_id": 1, "quantity": 2}, {"product_id": 5, "quantity": 1}],
    "customer": {
        "name": "Load Test",
        "email": "loadtest@example.com",
        "address": "1 Test Street",
        "city": "Cairo",
    },
}


@events.init_command_line_parser.add_listener
def add_target_rps(parser) -> None:
    parser.add_argument(
        "--target-rps",
        type=float,
        default=0.0,
        env_var="TARGET_RPS",
        help="Total orders per second shared by all users. 0 = fixed number of users.",
    )


class CheckoutUser(HttpUser):
    def on_start(self) -> None:
        self.next_order_at = time.monotonic()
        if self.environment.parsed_options.target_rps > 0:
            gevent.sleep(self.wait_time())

    def wait_time(self) -> float:
        target_rps = self.environment.parsed_options.target_rps
        if target_rps <= 0:
            return random.uniform(0.1, 0.5)
        # Follow a schedule, so slow replies do not lower the rate.
        user_rate = target_rps / max(1, self.environment.runner.target_user_count)
        self.next_order_at += random.expovariate(user_rate)
        return max(0.0, self.next_order_at - time.monotonic())

    @task
    def create_checkout(self) -> None:
        self.client.post(
            "/checkout",
            json=ORDER,
            name="POST /checkout",
        )
