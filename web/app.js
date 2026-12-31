// The page. It only ever writes text with textContent, so nothing in a ticket can become code.
const $ = (id) => document.getElementById(id);
const NAMES = {
  new: "the team is on it", said: "a yes or no is on its way", waiting: "waits for a team lead",
  answered: "answered", person: "for a person", broken: "broken, for a person",
};
let me = null;
let open = null;
let shown = "";

function add(parent, tag, text = "", more = {}) {
  const one = document.createElement(tag);
  one.textContent = text;
  Object.assign(one, more);
  return parent.appendChild(one);
}

async function call(path, body) {
  const options = body && { method: "POST", body };
  if (body && !(body instanceof FormData)) {
    options.body = JSON.stringify(body);
    options.headers = { "Content-Type": "application/json" };
  }
  const answer = await fetch(path, options);
  const words = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Error(typeof words.detail === "string" ? words.detail : "that didn't work");
  return words;
}

function showTickets(tickets) {
  $("tickets").replaceChildren();
  for (const one of tickets) {
    const button = add(add($("tickets"), "li"), "button", "", { type: "button", className: one.state });
    button.setAttribute("aria-pressed", one.ticket === open);
    add(button, "b", `${one.ticket} · ${NAMES[one.state]}`);
    add(button, "span", one.text, { dir: "auto" });
    button.addEventListener("click", () => ((open = one.ticket), refresh()));
  }
}

function askTheLead(box, one) {
  const { request, what, euros } = one.question;
  const form = add(box, "form", "", { className: "question" });
  add(form, "h3", `Give ${euros} back?`);
  add(form, "p", `${request}: ${what}, ${euros}, customer ${one.account}`);
  if (!me.lead) return add(form, "p", "A team lead has to answer this.");
  const words = add(add(form, "label", "If not, why? "), "input", "", { name: "words", maxLength: 300 });
  const say = async (yes) => {
    form.querySelectorAll("button").forEach((button) => (button.disabled = true));
    try {
      await call(`/tickets/${one.ticket}/answer`, { request, euros, yes, words: words.value });
      $("status").textContent = "";
    } catch (error) {
      $("status").textContent = error.message;
    }
    await refresh();
  };
  add(form, "button", `Yes, give ${euros} back`, { type: "button", onclick: () => say(true) });
  add(form, "button", "No", { type: "button", className: "no", onclick: () => say(false) });
}

function showTicket(one) {
  if (JSON.stringify(one) === shown) return; // don't redraw while somebody is typing
  shown = JSON.stringify(one);
  const box = $("ticket");
  box.replaceChildren();
  add(box, "h2", `Ticket ${one.ticket}, ${one.account}`);
  add(box, "blockquote", one.text, { dir: "auto" });
  if (one.state === "waiting") askTheLead(box, one);
  if (one.note) add(box, "p", `For you: ${one.note}`, { className: "note", dir: "auto" });
  one.letters.forEach((letter) => add(box, "pre", letter, { className: "letter" }));
  for (const [title, lines] of [
    ["What the team has found", (one.facts ?? []).flatMap((finding) => finding.facts)],
    ["Who did what", one.steps.map(({ at, step }) => `${new Date(at).toLocaleTimeString("en-GB")}  ${step}`)],
  ]) {
    const details = add(box, "details");
    add(details, "summary", title);
    lines.forEach((line) => add(details, "code", line));
  }
}

async function refresh() {
  showTickets(await call("/tickets"));
  if (open) showTicket(await call(`/tickets/${open}`));
}

async function enter() {
  me = await call("/me").catch(() => null);
  $("login").hidden = me !== null;
  $("desk").hidden = $("logout").hidden = me === null;
  $("who").textContent = me ? `${me.name}${me.lead ? ", team lead" : ""}` : "";
  if (me) await refresh();
}

$("login").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await call("/login", new FormData(event.target));
    $("status").textContent = "";
    await enter();
  } catch (error) {
    $("status").textContent = error.message;
  }
});

$("logout").addEventListener("click", async () => {
  await call("/logout", new FormData());
  location.reload();
});

$("new").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    open = (await call("/tickets", Object.fromEntries(new FormData(event.target)))).ticket;
    event.target.elements.text.value = "";
    await refresh();
  } catch (error) {
    $("status").textContent = error.message;
  }
});

setInterval(() => me && !document.hidden && refresh().catch(() => enter()), 2000);
await enter();
