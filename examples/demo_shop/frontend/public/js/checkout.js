import { api, cart, el, emptyState, money, orderIds, run, show, total } from "./shop.js";

const checkout = document.querySelector("#checkout");
const form = document.querySelector("#details");
const button = form.querySelector("button");

run(async () => {
  const lines = await cart.load();
  if (!lines.length) {
    checkout.replaceWith(emptyState("Your cart is empty."));
    return;
  }
  const currency = lines[0].product.currency;
  document.querySelector("#summary").replaceChildren(
    ...lines.map(({ product, quantity }) =>
      el(
        "p",
        { className: "row" },
        el("span", {}, `${quantity} × ${product.name}`),
        el("span", {}, money(product.price * quantity, currency)),
      ),
    ),
    el(
      "p",
      { className: "row sum" },
      el("span", {}, "Total"),
      el("span", {}, money(total(lines), currency)),
    ),
  );
  checkout.hidden = false;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    button.disabled = true;
    try {
      const order = await api("/checkout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          items: lines.map(({ product, quantity }) => ({ product_id: product.product_id, quantity })),
          customer: Object.fromEntries(new FormData(form)),
        }),
      });
      orderIds.add(order.order_id);
      if (order.status === "accepted") cart.clear();
      location.href = `order.html?id=${order.order_id}`;
    } catch (error) {
      show(error.message, true);
      button.disabled = false;
    }
  });
});
