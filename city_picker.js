// Suggests cities under the From and To fields. The fields stay ordinary
// Streamlit text inputs, so anything can be typed and the form works without this.
const FIELDS = ".st-key-form_origin input, .st-key-form_destination input";
const PIN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>';

// One plain letter per letter, so "ist" finds "İstanbul" and positions still match.
const plain = (text) => [...text].map((letter) =>
  ({ "ı": "i", "I": "i", "İ": "i", "ø": "o", "Ø": "o", "ł": "l", "ß": "s" })[letter]
  ?? (letter.normalize("NFD")[0] || letter).toLowerCase()).join("");

function rank(city, query) {
  const name = plain(city.name);
  if (name.startsWith(query)) return 0;
  const others = city.also.map(plain);
  const cityNames = others.slice(0, -2), country = others.slice(-2);
  if (cityNames.some((other) => other.startsWith(query))) return 1;
  if (name.split(/[\s-]/).some((word) => word.startsWith(query))) return 2;
  if (query.length > 2 && country.some((other) => other.startsWith(query))) return 3;
  if (query.length > 2 && name.includes(query)) return 4;
  return -1;
}

export default function ({ data, parentElement }) {
  parentElement.closePicker?.();
  let input = null, options = [], active = -1, first = null;  // first: the city Enter picks for typed letters
  const panel = document.createElement("div");
  panel.className = "city-panel";
  panel.id = "city-panel";
  panel.setAttribute("role", "listbox");
  panel.hidden = true;
  document.body.append(panel);

  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
  };

  function option(city, className) {
    const node = element("div", className);
    node.id = `city-option-${options.length}`;
    node.setAttribute("role", "option");
    node.setAttribute("aria-selected", "false");
    node.addEventListener("click", () => choose(city));
    options.push({ node, city });
    return node;
  }

  function mark(index) {
    options[active]?.node.setAttribute("aria-selected", "false");
    active = index;
    const node = options[active]?.node;
    node?.setAttribute("aria-selected", "true");
    node?.scrollIntoView({ block: "nearest" });
    if (node) input.setAttribute("aria-activedescendant", node.id);
    else input?.removeAttribute("aria-activedescendant");
  }

  function close() {
    panel.hidden = true;
    options = [];
    active = -1;
    first = null;
    input?.setAttribute("aria-expanded", "false");
    input?.removeAttribute("aria-activedescendant");
  }

  function choose(city) {
    // React only notices the new value through the input's own setter.
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(input, city.value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    close();
  }

  function place() {
    if (panel.hidden || !input) return;
    const field = (input.closest('[data-testid="stColumn"]') ?? input).getBoundingClientRect();
    const width = Math.min(panel.classList.contains("groups") ? 460 : 360, innerWidth - 24);
    const below = innerHeight - field.bottom - 20, above = field.top - 20;
    const up = below < 260 && above > below;
    panel.style.width = `${width}px`;
    panel.style.left = `${Math.max(12, Math.min(field.left, innerWidth - width - 12))}px`;
    panel.style.maxHeight = `${Math.min(440, up ? above : below)}px`;
    panel.style.top = up ? "auto" : `${field.bottom + 8}px`;
    panel.style.bottom = up ? `${innerHeight - field.top + 8}px` : "auto";
  }

  function show(typed) {
    const query = plain(typed.trim());
    options = [];
    active = -1;
    first = null;
    panel.replaceChildren();
    panel.classList.toggle("groups", !query);
    if (query) {
      const found = data.cities
        .map((city, order) => ({ city, order, rank: rank(city, query) }))
        .filter((match) => match.rank >= 0)
        .sort((a, b) => a.rank - b.rank || a.order - b.order)
        // The middle of a word only counts when nothing starts with the letters.
        .filter((match, _, [best]) => match.rank < 4 || best.rank === 4)
        .slice(0, 7);
      // Not for a country: "Japonya" is a destination of its own, not Tokyo.
      if (found[0]?.rank < 3) first = found[0].city;
      for (const { city } of found) {
        const row = option(city, "city-row");
        row.innerHTML = PIN;
        const name = element("span", "city-name");
        const at = plain(city.name).indexOf(query);
        const letters = [...city.name], length = [...query].length;
        if (at < 0) name.textContent = city.name;
        else name.append(letters.slice(0, at).join(""), element("b", "", letters.slice(at, at + length).join("")),
          letters.slice(at + length).join(""));
        row.append(name, element("span", "city-country", city.country));
        panel.append(row);
      }
    } else {
      for (const group of data.groups) {
        const box = element("div", "city-group");
        box.setAttribute("role", "group");
        box.setAttribute("aria-label", group.title);
        box.append(element("p", "", group.title));
        for (const city of group.cities) {
          const node = option(city, "city-cell");
          node.textContent = city.name;
          box.append(node);
        }
        panel.append(box);
      }
    }
    if (!options.length) return close();
    panel.hidden = false;
    panel.scrollTop = 0;
    input.setAttribute("aria-expanded", "true");
    place();
  }

  const field = (event) => (event.target instanceof Element && event.target.matches(FIELDS) ? event.target : null);
  const onOpen = (event) => {
    const target = field(event);
    if (!target) return;
    if (event.type === "click" && target === input && !panel.hidden) return;
    input = target;
    for (const [name, value] of Object.entries({
      role: "combobox", "aria-autocomplete": "list", "aria-controls": panel.id, "aria-haspopup": "listbox", spellcheck: "false",
    })) input.setAttribute(name, value);
    // A filled field shows the popular cities again, so it is easy to change.
    show("");
    if (input.value) input.select();
  };
  const onInput = (event) => {
    if (field(event) && event.isTrusted) {
      input = event.target;
      show(input.value);
    }
  };
  const onKey = (event) => {
    if (!field(event) || event.isComposing) return;
    if (panel.hidden) {
      if (event.key === "ArrowDown") { input = event.target; show(input.value); event.preventDefault(); }
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      const step = event.key === "ArrowDown" ? 1 : -1;
      mark(active < 0 && step < 0 ? options.length - 1 : (active + step + options.length) % options.length);
      event.preventDefault();
    } else if (event.key === "Enter") {  // only settles the city: the rest of the form may still be empty
      event.preventDefault();
      event.stopPropagation();
      const city = options[active]?.city ?? first;
      if (city) choose(city);
      else close();
    } else if (event.key === "Escape") {
      close();
    }
  };
  const onLeave = (event) => { if (field(event)) close(); };
  const keepFocus = (event) => event.preventDefault();

  panel.addEventListener("mousedown", keepFocus);
  const listeners = [
    ["focusin", onOpen], ["click", onOpen], ["input", onInput], ["keydown", onKey], ["focusout", onLeave],
    ["scroll", place],
  ];
  for (const [name, handler] of listeners) document.addEventListener(name, handler, true);
  window.addEventListener("resize", place);

  parentElement.closePicker = () => {
    for (const [name, handler] of listeners) document.removeEventListener(name, handler, true);
    window.removeEventListener("resize", place);
    panel.remove();
  };
  return parentElement.closePicker;
}
