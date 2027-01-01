import { addToCart, api, el, money, param, picture, run } from "./shop.js";

run(async () => {
  const product = await api(`/products/${encodeURIComponent(param("id"))}`);
  document.title = `${product.name} | Corner Store`;
  const quantity = el("input", { type: "number", min: 1, max: 20, value: 1, required: true });
  const form = el(
    "form",
    { className: "buy" },
    el("label", {}, "Quantity ", quantity),
    el("button", {}, "Add to cart"),
  );
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    addToCart(product, Number(quantity.value));
  });
  document.querySelector("#product").replaceChildren(
    el(
      "div",
      { className: "columns product" },
      picture(product),
      el(
        "div",
        {},
        el("p", { className: "muted" }, product.category),
        el("h1", {}, product.name),
        el("p", { className: "price large" }, money(product.price, product.currency)),
        el("p", {}, product.description),
        form,
      ),
    ),
  );
});
