import { cart, el, emptyState, money, picture, run, total } from "./shop.js";

const container = document.querySelector("#cart");

function line({ product, quantity }) {
  const input = el("input", {
    type: "number",
    min: 1,
    max: 20,
    value: quantity,
    ariaLabel: `Quantity of ${product.name}`,
  });
  input.addEventListener("change", () => {
    cart.set(product.product_id, Math.max(1, Math.trunc(Number(input.value)) || 1));
    run(render);
  });
  const remove = el("button", { className: "link", ariaLabel: `Remove ${product.name}` }, "Remove");
  remove.addEventListener("click", () => {
    cart.set(product.product_id, 0);
    run(render);
  });
  return el(
    "li",
    {},
    picture(product),
    el(
      "div",
      { className: "line-name" },
      el("a", { href: `product.html?id=${product.product_id}` }, product.name),
      el("span", { className: "muted" }, `${money(product.price, product.currency)} each`),
    ),
    input,
    el("strong", {}, money(product.price * quantity, product.currency)),
    remove,
  );
}

async function render() {
  const lines = await cart.load();
  if (!lines.length) {
    container.replaceChildren(emptyState("Your cart is empty."));
    return;
  }
  const count = lines.reduce((sum, { quantity }) => sum + quantity, 0);
  const sum = money(total(lines), lines[0].product.currency);
  container.replaceChildren(
    el(
      "div",
      { className: "columns with-summary" },
      el("ul", { className: "lines" }, ...lines.map(line)),
      el(
        "section",
        { className: "panel" },
        el("h2", {}, "Summary"),
        el("p", { className: "row" }, el("span", {}, "Items"), el("span", {}, count)),
        el("p", { className: "row" }, el("span", {}, "Delivery"), el("span", {}, "Free")),
        el("p", { className: "row sum" }, el("span", {}, "Total"), el("span", {}, sum)),
        el("a", { href: "checkout.html", className: "button" }, "Go to checkout"),
      ),
    ),
  );
}

run(render);
