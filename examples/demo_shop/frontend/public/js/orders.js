import { api, el, emptyState, money, orderIds, run } from "./shop.js";

run(async () => {
  // An order may be missing if the database was reset since it was placed.
  const results = await Promise.allSettled(orderIds.all().map((id) => api(`/orders/${id}`)));
  const orders = results.flatMap((result) => (result.status === "fulfilled" ? [result.value] : []));
  const container = document.querySelector("#orders");
  if (!orders.length) {
    container.replaceChildren(emptyState("You have no orders yet."));
    return;
  }
  container.replaceChildren(
    ...orders.map((order) =>
      el(
        "a",
        { className: "panel order", href: `order.html?id=${order.order_id}` },
        el("span", {}, new Date(order.created_at).toLocaleString()),
        el("span", {}, order.items.map((item) => `${item.quantity} × ${item.name}`).join(", ")),
        el("span", {}, order.status === "accepted" ? "Accepted" : "Payment declined"),
        el("strong", {}, money(order.total, order.currency)),
      ),
    ),
  );
});
