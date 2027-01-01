import { api, el, money, picture, run, show } from "./shop.js";

const $ = (selector) => document.querySelector(selector);
const login = $("#login");
const manager = $("#manager");
const editor = $("#editor");
const preview = $("#preview");
const dialog = $("#confirm");
let editing = null;

const admin = (path, options = {}) =>
  api(`/admin${path}`, { ...options, headers: { "X-Admin-Request": "1", ...options.headers } });

function showLogin(visible) {
  login.hidden = !visible;
  manager.hidden = visible;
  $("#signout").hidden = visible;
}

/** Run an admin task, returning to the sign-in form if the session has ended. */
async function attempt(task, button) {
  if (button) button.disabled = true;
  try {
    await task();
  } catch (error) {
    if (error.status === 401) showLogin(true);
    show(error.message, true);
  } finally {
    if (button) button.disabled = false;
  }
}

function showPreview(source) {
  if (preview.src.startsWith("blob:")) URL.revokeObjectURL(preview.src);
  preview.hidden = !source;
  if (source) preview.src = source;
}

function edit(product) {
  editing = product;
  editor.reset();
  if (product) {
    for (const name of ["name", "category", "price", "description"]) {
      editor.elements[name].value = product[name];
    }
  }
  editor.elements.image.required = !product;
  $("#editor-title").textContent = product ? `Edit ${product.name}` : "Add a product";
  $("#save").textContent = product ? "Save changes" : "Add product";
  $("#cancel").hidden = !product;
  showPreview(product && picture(product).src);
}

function confirmRemoval(product) {
  dialog.querySelector("strong").textContent = product.name;
  dialog.returnValue = "";
  dialog.onclose = () => {
    if (dialog.returnValue !== "remove") return;
    attempt(async () => {
      await admin(`/products/${product.product_id}`, { method: "DELETE" });
      if (editing?.product_id === product.product_id) edit(null);
      await load();
      show(`${product.name} removed`);
    });
  };
  dialog.showModal();
}

function line(product) {
  const change = el("button", { className: "link", ariaLabel: `Edit ${product.name}` }, "Edit");
  change.addEventListener("click", () => {
    edit(product);
    editor.scrollIntoView({ block: "center" });
    editor.elements.name.focus({ preventScroll: true });
  });
  const remove = el("button", { className: "link", ariaLabel: `Remove ${product.name}` }, "Remove");
  remove.addEventListener("click", () => confirmRemoval(product));
  return el(
    "li",
    {},
    picture(product),
    el(
      "div",
      { className: "line-name" },
      el("a", { href: `product.html?id=${product.product_id}` }, product.name),
      el("span", { className: "muted" }, `${product.category}, ${money(product.price, product.currency)}`),
    ),
    el("div", {}, change, remove),
  );
}

async function load() {
  const products = await admin("/products");
  const categories = new Set(products.map((product) => product.category));
  $("#list").replaceChildren(...products.map(line));
  $("#category-list").replaceChildren(...[...categories].map((value) => el("option", { value })));
  showLogin(false);
}

login.addEventListener("submit", (event) => {
  event.preventDefault();
  attempt(async () => {
    await admin("/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: login.elements.password.value }),
    });
    login.reset();
    $("#message").hidden = true;
    edit(null);
    await load();
  }, login.querySelector("button"));
});

editor.addEventListener("submit", (event) => {
  event.preventDefault();
  attempt(async () => {
    const data = new FormData(editor);
    if (!data.get("image")?.size) data.delete("image");
    const product = await admin(editing ? `/products/${editing.product_id}` : "/products", {
      method: editing ? "PUT" : "POST",
      body: data,
    });
    const added = !editing;
    edit(null);
    await load();
    show(added ? `${product.name} is now in the shop` : `${product.name} saved`);
  }, $("#save"));
});

editor.elements.image.addEventListener("change", ({ target }) => {
  if (target.files[0]) showPreview(URL.createObjectURL(target.files[0]));
});
$("#cancel").addEventListener("click", () => edit(null));
$("#signout button").addEventListener("click", () =>
  attempt(async () => {
    await admin("/logout", { method: "POST" });
    showLogin(true);
  }),
);

run(async () => {
  edit(null);
  try {
    await load();
  } catch (error) {
    if (error.status !== 401) throw error;
    showLogin(true);
  }
});
