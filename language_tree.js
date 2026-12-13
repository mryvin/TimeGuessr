// The Locations page's language tree, mounted as a Streamlit component.
// Each writing system that is opened gets a card; inside it, every opened
// group is a labelled cluster of chips that wraps across the width, so the
// whole tree takes a few rows instead of one row per language. Closed writing
// systems share the last card.
//
// The page sends {nodes, roots, picked, find, defaultHelp}. A click sends an
// "action" back: {type: "open" | "close" | "pick" | "preset" | "find", node}.
// Hovering a name tells the map, which dims the places that don't use it.

const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

function chip(name, node, picked) {
  const knob = node.group
    ? `<span class="knob" data-act="open" data-node="${esc(name)}" title="Split ${esc(name)} up">+</span>` : "";
  return `<span class="chip${node.group ? " group" : ""}${name === picked ? " on" : ""}"
      data-act="pick" data-node="${esc(name)}" title="${esc(node.path || name)}">
    <i style="background:${node.colour}"></i>${esc(name)}<b>${node.count}</b>${knob}</span>`;
}

// An opened group: its name, then its branches, all wrapping together
function cluster(name, nodes, picked, depth) {
  const node = nodes[name];
  const body = node.kids.map(kid => nodes[kid].open
    ? cluster(kid, nodes, picked, depth + 1) : chip(kid, nodes[kid], picked)).join("");
  return `<span class="cluster d${depth % 2}">
    <span class="label${name === picked ? " on" : ""}" data-act="pick" data-node="${esc(name)}"
        title="${esc(node.path || name)}">${esc(name)}<b>${node.count}</b></span>
    <span class="knob" data-act="close" data-node="${esc(name)}" title="Merge ${esc(name)} back together">−</span>
    ${body}</span>`;
}

function render(root, data, send) {
  const { nodes, roots, picked } = data;
  const open = roots.filter(r => nodes[r].open);
  const closed = roots.filter(r => !nodes[r].open);
  const card = name => {
    const node = nodes[name];
    // The writing system's name leads its own row of chips
    return `<div class="card"><div class="body">
      <span class="label head${name === picked ? " on" : ""}" data-act="pick" data-node="${esc(name)}">${esc(name)}<b>${node.count}</b></span>
      <span class="knob" data-act="close" data-node="${esc(name)}" title="Merge ${esc(name)} back together">−</span>
      ${node.kids.map(kid => nodes[kid].open
        ? cluster(kid, nodes, picked, 0) : chip(kid, nodes[kid], picked)).join("")}</div>
    </div>`;
  };

  root.querySelector(".bar").innerHTML = `
    <span class="presets">
      <button data-act="preset" data-node="default" title="${esc(data.defaultHelp)}">Default</button>
      <button data-act="preset" data-node="none" title="Merge everything back into its writing system">Top groups</button>
      <button data-act="preset" data-node="all" title="Open every group">Every language</button>
    </span>
    <input class="find" list="lt-find" placeholder="Find a language…">
    <datalist id="lt-find">${data.find.map(([n, p]) =>
      `<option value="${esc(n)}">${esc(p)}</option>`).join("")}</datalist>
    ${picked !== "All" ? `<span class="showing">Only <b>${esc(picked)}</b>
      <button data-act="pick" data-node="${esc(picked)}" title="Show every language again">Show all ✕</button></span>` : ""}
    <span class="hint">Click a name to show only it · + splits a group · − merges it</span>`;

  root.querySelector(".cards").innerHTML = open.map(card).join("") +
    (closed.length ? `<div class="card loose"><div class="body">${
      closed.map(r => chip(r, nodes[r], picked)).join("")}</div></div>` : "");

  const input = root.querySelector(".find");
  input.addEventListener("change", () => {
    if (nodes[input.value]) send({ type: "find", node: input.value });
  });
}

export default function ({ data, parentElement, setTriggerValue }) {
  const root = parentElement.querySelector(".ltree");
  const send = action => setTriggerValue("action", action);
  root.__send = send;
  if (!root.__wired) {
    root.__wired = true;
    root.addEventListener("click", event => {
      const target = event.target.closest("[data-act]");
      if (!target) return;
      event.stopPropagation();
      root.__send({ type: target.dataset.act, node: target.dataset.node });
    });
    // Hovering a name highlights its places on the map
    let over = null;
    root.addEventListener("pointerover", event => {
      const target = event.target.closest('[data-act="pick"]');
      const name = target && !target.closest(".showing") ? target.dataset.node : null;
      if (name === over) return;
      over = name;
      window.dispatchEvent(new CustomEvent("loc-language-hover", { detail: name }));
    });
    root.addEventListener("pointerleave", () => {
      over = null;
      window.dispatchEvent(new CustomEvent("loc-language-hover", { detail: null }));
    });
  }
  render(root, data, send);
}
