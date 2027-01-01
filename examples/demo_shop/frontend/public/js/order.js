import { api, el, money, param, run } from "./shop.js";

run(async () => {
  const order = await api(`/orders/${encodeURIComponent(param("id"))}`);
  const accepted = order.status === "accepted";
  const { name, email, address, city } = order.customer;
  document.querySelector("#order").replaceChildren(
    el("h1", {}, accepted ? "Thank you, your order is placed" : "Your payment was declined"),
    el(
      "p",
      { className: "muted order-meta" },
      `Order ${order.order_id}`,
      el("br"),
      new Date(order.created_at).toLocaleString(),
    ),
    el(
      "div",
      { className: "columns" },
      el(
        "section",
        { className: "panel receipt" },
        el("h2", {}, "Items"),
        ...order.items.map((item) =>
          el(
            "p",
            { className: "row" },
            el("span", {}, `${item.quantity} × ${item.name}`),
            el("span", {}, money(item.unit_price * item.quantity, order.currency)),
          ),
        ),
        el(
          "p",
          { className: "row sum" },
          el("span", {}, "Total"),
          el("span", {}, money(order.total, order.currency)),
        ),
      ),
      el(
        "section",
        { className: "panel" },
        el("h2", {}, "Delivery"),
        ...[name, address, city, email].map((text) => el("p", {}, text)),
      ),
    ),
    el(
      "p",
      { className: "actions" },
      accepted
        ? el("a", { href: "/", className: "button" }, "Continue shopping")
        : el("a", { href: "cart.html", className: "button" }, "Back to cart"),
    ),
  );
});
