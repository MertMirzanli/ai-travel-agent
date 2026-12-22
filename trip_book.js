// The trip as a book: text on the left page, a 3D map on the right one.
const LIBRARY = "https://cdn.jsdelivr.net/npm/maplibre-gl@5.24.2/dist/maplibre-gl";
const SCRIPT_HASH = "sha384-X6kbdejl82fAIaiA17OIV7LfhWyT6rQvwuUjE6h1+vcrMM+DMjVkzy6lgHDrNksF";
const STYLE_HASH = "sha384-uTttxo/aOKbdE5RlD/SPzSDoDmNvGlUYPjONi2MN/b7c9HPSvW07OIuyP7uL6jxK";
const MAP_STYLE = "https://tiles.openfreemap.org/styles/liberty";
const COLORS = [
  ["background", "background-color", "#F4F0E6"], ["water", "fill-color", "#A8CCD2"], ["building-3d", "fill-extrusion-color", "#EBDDC2"],
  ["waterway_river", "line-color", "#A8CCD2"], ["waterway_other", "line-color", "#A8CCD2"], ["park", "fill-color", "#CFE0C8"],
];
const TURN = 850, STAY = 6000;

function load(tag, attributes) {
  return new Promise((resolve, reject) => {
    const node = Object.assign(document.createElement(tag), attributes, { crossOrigin: "anonymous", onload: resolve });
    node.onerror = () => { node.remove(); reject(new Error("map library")); };
    document.head.append(node);
  });
}

// Only fetched when somebody opens a book.
function mapLibrary() {
  window.tripBookLibrary ??= Promise.all([
    load("link", { rel: "stylesheet", href: `${LIBRARY}.css`, integrity: STYLE_HASH }),
    load("script", { src: `${LIBRARY}.js`, integrity: SCRIPT_HASH }),
  ]).then(() => window.maplibregl).catch((error) => {
    window.tripBookLibrary = null;
    throw error;
  });
  return window.tripBookLibrary;
}

function make(tag, className, ...content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...content.filter((part) => part !== null && part !== undefined && part !== ""));
  return node;
}

function button(className, label, onClick, ...content) {
  const node = make("button", className, ...(content.length ? content : [label]));
  node.type = "button";
  if (content.length) node.setAttribute("aria-label", label);
  node.addEventListener("click", onClick);
  return node;
}

function link(url, text) {
  const node = make("a", "", text);
  Object.assign(node, { href: url, target: "_blank", rel: "noopener" });
  return node;
}

function picture(photo, className, name) {
  const box = make("figure", className);
  if (!photo) return box;
  const image = make("img");
  Object.assign(image, { src: photo.url, alt: name });
  box.append(image, make("figcaption", "", link(photo.source, photo.credit)));
  return box;
}

const icon = (path) => {
  const box = make("span", "tb-icon");
  box.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
  return box;
};
const ICONS = {
  back: "M15 5l-7 7 7 7", next: "M9 5l7 7-7 7", close: "M6 6l12 12M18 6L6 18",
  play: "M8 5l11 7-11 7z", pause: "M8 5v14M16 5v14",
};

function kilometres(a, b) {
  const rad = Math.PI / 180;
  const x = (b.lon - a.lon) * rad * Math.cos(((a.lat + b.lat) / 2) * rad), y = (b.lat - a.lat) * rad;
  return Math.hypot(x, y) * 6371;
}

function openBook(book, language, onClose) {
  const text = book.labels;
  const stops = book.days.flatMap((day) => day.stops);
  const pages = [{ kind: "cover" }, ...book.days.map((day) => ({ kind: "day", day }))];
  if (book.budget || book.tips.length) pages.push({ kind: "end" });
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const narrow = matchMedia("(max-width: 820px)");
  const seen = new Map(); // page number -> picture of its map, for turning back to it
  let page = 0, stop = -1, turning = false, map = null, pins = [], timer = 0, playing = false, closed = false;

  const dialog = make("dialog", "tb");
  dialog.setAttribute("aria-label", `${text.title}: ${book.city}`);
  const left = make("div", "tb-page tb-left"), right = make("div", "tb-page tb-right");
  const canvas = make("div", "tb-map"), card = make("div", "tb-card"), over = make("div", "tb-over");
  right.append(canvas, card, over);
  const spread = make("div", "tb-spread", left, right);
  const back = button("tb-turn", text.back, () => user(() => turn(page - 1)), icon(ICONS.back));
  const next = button("tb-turn", text.next, () => user(() => turn(page + 1)), icon(ICONS.next));
  const play = button("tb-play", text.play, () => (playing ? pause() : start()));
  const tabs = make("nav", "tb-tabs", ...pages.map((item, number) => button(
    "tb-tab", { cover: text.cover, day: item.day?.label, end: text.end }[item.kind], () => user(() => turn(number)),
  )));
  dialog.append(
    make("header", "tb-head", make("p", "", book.city), play,
      button("tb-close", text.close, () => dialog.close(), icon(ICONS.close))),
    make("div", "tb-stage", back, spread, next), tabs,
  );

  // ---- the left page
  function leftPage(number) {
    const { kind, day } = pages[number];
    if (kind === "cover") {
      const cover = picture(book.cover, "tb-cover", book.city);
      cover.append(make("div", "tb-cover-text", make("h2", "", book.city), make("p", "", book.facts)));
      return make("div", "tb-sheet", cover, make("div", "tb-text", make("h3", "", book.title), make("p", "", book.overview)));
    }
    if (kind === "end") {
      const sheet = make("div", "tb-sheet"), body = make("div", "tb-text");
      if (book.budget) {
        body.append(make("h3", "", text.budget));
        for (const item of book.budget.items) {
          const bar = make("i");
          bar.style.setProperty("--share", item.share);
          body.append(make("div", "tb-bar", make("span", "", item.name), make("b", "", item.amount), bar));
        }
        for (const sum of book.budget.sums) {
          body.append(make("div", sum.over ? "tb-sum tb-over-budget" : "tb-sum", make("span", "", sum.name), make("b", "", sum.amount)));
        }
        body.append(make("p", "tb-note", text.estimate), make("div", "tb-more", ...tips()));
      } else {
        body.append(...tips());
      }
      sheet.append(body);
      return sheet;
    }
    const photo = picture(day.photo, "tb-photo", day.stops.find((item) => item.photo)?.name ?? "");
    if (!day.photo) photo.append(make("span", "tb-photo-label", day.label));
    const body = make("div", "tb-text", make("p", "tb-when", day.when), make("h3", "", day.title || day.label));
    for (const slot of day.slots) {
      body.append(slot.name ? make("div", "tb-slot", make("b", "", slot.name), make("p", "", slot.text)) : make("p", "", slot.text));
    }
    return make("div", "tb-sheet", photo, body);
  }

  function tips() {
    return book.tips.flatMap((section) => [
      make("h3", "", section.title),
      ...section.lines.map((line) => (line.name
        ? make("div", "tb-tip", make("b", "", line.name), make("p", "", line.text)) : make("p", "", line.text))),
    ]);
  }

  // ---- the right page
  function showCard() {
    const { kind, day } = pages[page];
    card.replaceChildren();
    card.hidden = kind !== "day" || !day.stops.length;
    if (card.hidden) return;
    const item = day.stops[stop];
    const following = day.stops[stop + 1];
    if (!item) {
      const list = make("ol", "tb-stops", ...day.stops.map((other, number) => make("li", "", button(
        "tb-stop", other.name, () => user(() => visit(number)),
      ))));
      card.append(make("div", "tb-card-text", make("p", "tb-card-title", text.stops), list));
      return;
    }
    const about = make("div", "tb-card-text", make("p", "tb-card-title", item.name));
    if (item.text) about.append(make("p", "tb-about", item.text));
    if (item.url) about.append(make("p", "tb-note", link(item.url, text.source)));
    const actions = make("div", "tb-actions");
    if (following) {
      const far = kilometres(item, following);
      const distance = far.toLocaleString(language, { maximumFractionDigits: far < 10 ? 1 : 0 });
      actions.append(button("tb-go", following.name, () => user(() => visit(stop + 1)),
        text.next_stop.replace("{place}", following.name)), make("span", "tb-note", text.distance.replace("{km}", distance)));
    } else if (page < pages.length - 1) {
      const coming = pages[page + 1];
      actions.append(button("tb-go", "", () => user(() => turn(page + 1)),
        coming.kind === "day" ? text.next_day.replace("{day}", coming.day.label) : text.to_end));
    }
    about.append(actions);
    if (item.photo) card.append(picture(item.photo, "tb-card-photo", item.name));
    card.append(about);
  }

  function pin(place, label, onClick) {
    const node = button("tb-pin", place.name, onClick, make("span", "", label), make("em", "", place.name));
    pins.push(new window.maplibregl.Marker({ element: node, anchor: "bottom" }).setLngLat([place.lon, place.lat]).addTo(map));
    return node;
  }

  function showMap(arriving) {
    if (!map) return;
    const { kind, day } = pages[page];
    pins.forEach((marker) => marker.remove());
    pins = [];
    const shown = kind === "day" && day.stops.length ? day.stops : stops;
    if (kind === "day" && day.stops.length) {
      day.stops.forEach((place, number) => pin(place, number + 1, () => user(() => visit(number))));
    } else {
      book.days.forEach((item, number) => item.stops.forEach((place) => pin(place, item.number, () => user(() => turn(number + 1)))));
    }
    canvas.classList.toggle("tb-crowded", kind !== "day" || !day.stops.length);
    map.getSource("route")?.setData({
      type: "Feature", properties: {},
      geometry: { type: "LineString", coordinates: kind === "day" && day.stops.length > 1 ? shown.map((place) => [place.lon, place.lat]) : [] },
    });
    const box = shown.reduce((sum, place) => sum.extend([place.lon, place.lat]), new window.maplibregl.LngLatBounds());
    const height = canvas.clientHeight;
    map.setPadding({ top: 0, bottom: 0, left: 0, right: 0 }); // a visited stop leaves its own behind
    const camera = map.cameraForBounds(box, {
      padding: { top: height * 0.2, bottom: height * (kind === "day" ? 0.38 : 0.16), left: 60, right: 60 },
      maxZoom: 15.2, bearing: -18,
    });
    if (!camera) return; // the map is hidden on this page
    const view = { ...camera, pitch: 52, bearing: -18 };
    if (arriving && !still.matches) {
      map.jumpTo({ ...view, zoom: view.zoom - 0.9, pitch: 30 });
      map.easeTo({ ...view, duration: 2200 });
    } else {
      map.jumpTo(view);
    }
  }

  function visit(number) {
    stop = number;
    const place = pages[page].day.stops[number];
    pins.forEach((marker, order) => marker.getElement().classList.toggle("tb-on", order === number));
    showCard();
    map?.flyTo({
      center: [place.lon, place.lat], zoom: 16.3, pitch: 62, bearing: map.getBearing() + 35,
      padding: { top: 50, left: 0, right: 0, bottom: Math.min(card.offsetHeight + 20, canvas.clientHeight * 0.6) },
      duration: still.matches ? 0 : 2600,
    });
  }

  // ---- turning pages
  function photograph() {
    return new Promise((resolve) => {
      if (!map || pages[page].kind === "end") return resolve(null);
      const late = setTimeout(() => resolve(null), 300);
      map.once("render", () => { // the picture is only there while the map is being drawn
        clearTimeout(late);
        const source = map.getCanvas(), copy = make("canvas");
        copy.width = source.width / 2;
        copy.height = source.height / 2;
        copy.getContext("2d").drawImage(source, 0, 0, copy.width, copy.height);
        resolve(copy);
      });
      map.triggerRepaint();
    });
  }

  function rightFace(number) {
    if (pages[number].kind === "end" && book.budget) return make("div", "tb-sheet", make("div", "tb-text", ...tips()));
    return seen.get(number) ?? make("div", "tb-sheet");
  }

  function settle(arriving) {
    const { kind } = pages[page];
    spread.classList.toggle("tb-last", kind === "end");
    over.replaceChildren();
    over.hidden = !(kind === "end" && book.budget && book.tips.length);
    if (!over.hidden) over.append(rightFace(page));
    showCard();
    showMap(arriving);
    back.disabled = page === 0;
    next.disabled = page === pages.length - 1;
    [...tabs.children].forEach((tab, number) => tab.toggleAttribute("aria-current", number === page));
    const tab = tabs.children[page];
    tabs.scrollTo({ left: tab.offsetLeft - (tabs.clientWidth - tab.offsetWidth) / 2, behavior: "smooth" });
  }

  async function turn(number) {
    if (turning || number === page || number < 0 || number >= pages.length) return;
    turning = true;
    const forward = number > page, from = page;
    const drawn = await photograph();
    if (closed) return;
    if (drawn) seen.set(from, drawn);
    const sheet = leftPage(number);
    if (still.matches || narrow.matches) {
      page = number;
      stop = -1;
      left.replaceChildren(sheet);
      left.scrollTop = 0;
      settle(true);
      if (!still.matches) sheet.animate([{ opacity: 0, transform: `translateX(${forward ? 24 : -24}px)` }, { opacity: 1, transform: "none" }], 260);
      turning = false;
      return;
    }
    const front = make("div", "tb-face", rightFace(forward ? from : number));
    const behind = make("div", "tb-face tb-behind", forward ? sheet.cloneNode(true) : left.firstChild.cloneNode(true));
    const leaf = make("div", "tb-leaf", front, behind);
    spread.append(leaf);
    if (forward) { // the next map is already lying under the page that is being lifted
      page = number;
      stop = -1;
      settle(true);
    } else {
      left.replaceChildren(sheet);
    }
    const flat = "rotateY(0deg)", over180 = "rotateY(-180deg)";
    await leaf.animate([{ transform: forward ? flat : over180 }, { transform: forward ? over180 : flat }],
      { duration: TURN, easing: "cubic-bezier(.45,.05,.3,1)", fill: "forwards" }).finished;
    if (forward) {
      left.replaceChildren(sheet);
    } else {
      page = number;
      stop = -1;
      settle(false);
      await leaf.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 300, delay: 120, fill: "forwards" }).finished;
    }
    left.scrollTop = 0;
    leaf.remove();
    turning = false;
  }

  // ---- the tour that runs by itself
  function start() {
    playing = true;
    play.textContent = text.pause;
    step();
  }
  function pause() {
    playing = false;
    clearTimeout(timer);
    play.textContent = text.play;
  }
  function user(action) {
    pause();
    action();
  }
  function step() {
    clearTimeout(timer);
    if (!playing) return;
    const count = pages[page].day?.stops.length ?? 0;
    if (page === pages.length - 1) return pause();
    const onStop = map && stop < count - 1;
    if (onStop) visit(stop + 1);
    else turn(page + 1);
    timer = setTimeout(step, onStop ? STAY : 4200);
  }

  dialog.addEventListener("keydown", (event) => {
    if (event.target.closest(".maplibregl-canvas") || event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.key === "ArrowRight") user(() => turn(page + 1));
    else if (event.key === "ArrowLeft") user(() => turn(page - 1));
  });
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  dialog.addEventListener("close", () => {
    closed = true;
    pause();
    map?.remove();
    dialog.remove();
    onClose();
  });

  document.body.append(dialog);
  dialog.showModal();
  left.replaceChildren(leftPage(0));
  settle(false);

  mapLibrary().then((library) => {
    if (closed) return;
    map = new library.Map({
      container: canvas, style: MAP_STYLE, center: [stops[0].lon, stops[0].lat], zoom: 11, pitch: 52,
      attributionControl: false, dragRotate: true, maxPitch: 70,
    });
    map.addControl(new library.AttributionControl({ compact: true }), "top-left");
    map.addControl(new library.NavigationControl({ visualizePitch: true }), "top-right");
    map.on("dragstart", () => pause());
    map.once("style.load", () => {
      for (const layer of map.getStyle().layers) {
        const road = layer.type === "line" && /^(road|bridge|tunnel)_/.test(layer.id) && !/rail/.test(layer.id);
        if (/^poi|shield|one_way|^label_other|^airport/.test(layer.id)) map.setLayoutProperty(layer.id, "visibility", "none");
        else if (road) map.setPaintProperty(layer.id, "line-color", /casing/.test(layer.id) ? "#DDD5C2" : "#FFFFFF");
        else if (layer.type === "symbol" && JSON.stringify(layer.layout?.["text-field"] ?? "").includes("name")) {
          map.setLayoutProperty(layer.id, "text-field", ["coalesce", ["get", `name:${language}`], ["get", "name:latin"], ["get", "name"]]);
        }
      }
      for (const [id, property, color] of COLORS) if (map.getLayer(id)) map.setPaintProperty(id, property, color);
      map.addSource("route", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      map.addLayer({
        id: "route", type: "line", source: "route", layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#B93C14", "line-width": 4, "line-dasharray": [0.2, 2] },
      });
      showMap(true);
    });
    // The credit folds into its (i) button once it has been seen, so that it doesn't cover the pins.
    map.once("idle", () => setTimeout(() => {
      canvas.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
    }, 4000));
  }).catch(() => { // no connection or no 3D graphics: the stops are still listed
    canvas.replaceChildren(make("p", "tb-no-map", text.no_map));
  });
  return dialog;
}

export default function ({ data, parentElement }) {
  const version = JSON.stringify(data);
  if (parentElement.bookVersion === version) return parentElement.closeBook;
  parentElement.closeBook?.();
  parentElement.bookVersion = version;
  let dialog = null;
  const pageImage = (photo) => {
    const node = make("span", "tb-mini-page");
    if (photo) node.style.backgroundImage = `url("${photo.url.replaceAll('"', "%22")}")`;
    return node;
  };
  const photos = [data.cover, ...data.days.map((day) => day.photo)].filter(Boolean);
  const opener = button("tb-open", data.labels.open, () => {
    dialog ??= openBook(data, data.language, () => { dialog = null; opener.focus(); });
  });
  const teaser = make("div", "tb-teaser",
    make("div", "tb-teaser-text", make("p", "tb-teaser-title", data.labels.title), make("p", "", data.labels.teaser), opener),
    make("div", "tb-mini", pageImage(photos[0]), pageImage(photos[1])));
  teaser.querySelector(".tb-mini").addEventListener("click", () => opener.click());
  parentElement.querySelector(".tb-teaser")?.remove();
  parentElement.append(teaser);
  parentElement.closeBook = () => {
    dialog?.close();
    teaser.remove();
    parentElement.bookVersion = null;
  };
  return parentElement.closeBook;
}
