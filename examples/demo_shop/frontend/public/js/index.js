import { addToCart, api, el, money, picture, run } from "./shop.js";

const grid = document.querySelector("#products");
const search = document.querySelector("#search");
const categories = document.querySelector("#categories");
let products = [];
let category = "All";

function card(product) {
  const button = el("button", { ariaLabel: `Add ${product.name} to cart` }, "Add to cart");
  button.addEventListener("click", () => addToCart(product, 1));
  return el(
    "article",
    { className: "card" },
    el(
      "a",
      { href: `product.html?id=${product.product_id}` },
      picture(product),
      el("h2", {}, product.name),
    ),
    el(
      "div",
      { className: "card-foot" },
      el("p", { className: "price" }, money(product.price, product.currency)),
      button,
    ),
  );
}

function render() {
  const text = search.value.trim().toLowerCase();
  const matches = products.filter(
    (product) =>
      (category === "All" || product.category === category) &&
      `${product.name} ${product.description}`.toLowerCase().includes(text),
  );
  grid.replaceChildren(...matches.map(card));
  if (!matches.length) grid.append(el("p", {}, "No products match your search."));
  for (const button of categories.children) {
    button.ariaPressed = String(button.textContent === category);
  }
}

run(async () => {
  products = await api("/products");
  for (const name of ["All", ...new Set(products.map((product) => product.category))]) {
    const button = el("button", { className: "chip" }, name);
    button.addEventListener("click", () => {
      category = name;
      render();
    });
    categories.append(button);
  }
  search.addEventListener("input", render);
  render();
});
