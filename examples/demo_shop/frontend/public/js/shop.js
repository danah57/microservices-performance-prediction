// Shared by every page: API calls, the cart, and small DOM helpers.
const message = document.querySelector("#message");

export const param = (name) => new URLSearchParams(location.search).get(name);

export const money = (amount, currency = "USD") =>
  new Intl.NumberFormat("en-US", { style: "currency", currency }).format(amount);

function errorText(status, detail) {
  if (detail?.message) return detail.message;
  if (Array.isArray(detail)) {
    return `Please check: ${detail.map((problem) => problem.loc.at(-1)).join(", ")}`;
  }
  if (status === 413) return "The image must be 5 MB or smaller";
  if (status === 429) return "Too many attempts. Wait a minute and try again.";
  return `Something went wrong (error ${status})`;
}

export async function api(path, options) {
  const response = await fetch(`/api${path}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw Object.assign(new Error(errorText(response.status, body.detail)), {
      status: response.status,
    });
  }
  return response.status === 204 ? null : response.json();
}

let hideTimer;

/** Show an error until the next message, or a confirmation for a few seconds. */
export function show(text, isError = false) {
  clearTimeout(hideTimer);
  message.textContent = text;
  message.classList.toggle("error", isError);
  message.hidden = false;
  if (!isError) hideTimer = setTimeout(() => (message.hidden = true), 5000);
}

export function addToCart(product, quantity) {
  cart.add(product.product_id, quantity);
  show(`${product.name} added`);
  message.append(el("a", { href: "cart.html" }, "View cart"));
}

/** Create an element. Text is never parsed as HTML. */
export function el(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children);
  return element;
}

/** An uploaded photo, or the drawing that comes with the original products. */
export const picture = ({ product_id: id, image_version: version }) =>
  version
    ? el("img", { src: `/api/products/${id}/image?v=${version}`, alt: "", className: "picture photo" })
    : el("img", { src: `/images/${id}.svg`, alt: "", className: "picture" });

export const emptyState = (text) =>
  el("div", { className: "empty" }, el("p", {}, text), el("a", { href: "/", className: "button" }, "Browse products"));

function read(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}

/** The cart maps product ids to quantities. Prices always come from the server. */
export const cart = {
  items: () => read("cart", {}),
  set(id, quantity) {
    const items = cart.items();
    if (quantity > 0) {
      items[id] = Math.min(quantity, 20);
    } else {
      delete items[id];
    }
    localStorage.setItem("cart", JSON.stringify(items));
    updateCount();
  },
  add: (id, quantity) => cart.set(id, (cart.items()[id] ?? 0) + quantity),
  clear() {
    localStorage.removeItem("cart");
    updateCount();
  },
  /** Load the products in the cart, dropping any that are no longer sold. */
  async load() {
    const items = cart.items();
    const ids = Object.keys(items);
    if (!ids.length) return [];
    const products = await api(`/products?${ids.map((id) => `ids=${id}`).join("&")}`);
    for (const id of ids) {
      if (!products.some((product) => product.product_id === Number(id))) cart.set(id, 0);
    }
    return products.map((product) => ({ product, quantity: items[product.product_id] }));
  },
};

export const total = (lines) =>
  lines.reduce((sum, { product, quantity }) => sum + product.price * quantity, 0);

export const orderIds = {
  all: () => read("orders", []),
  add: (id) => localStorage.setItem("orders", JSON.stringify([id, ...orderIds.all()].slice(0, 20))),
};

function updateCount() {
  const count = Object.values(cart.items()).reduce((sum, quantity) => sum + quantity, 0);
  document.querySelector("#cart-count").textContent = count;
}

export const run = (task) => task().catch((error) => show(error.message, true));

for (const link of document.querySelectorAll("nav a")) {
  if (link.pathname === location.pathname) link.ariaCurrent = "page";
}
updateCount();
addEventListener("storage", updateCount);
