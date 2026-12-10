(() => {
  "use strict";

  const map = document.getElementById("map");
  const tiles = document.getElementById("tiles");
  const overlay = document.getElementById("overlay");
  const scaleBar = document.getElementById("scale-bar");
  if (!map || !tiles || !overlay) return;

  const Z = 16;
  const TILE = 256;
  const WORLD = TILE * 2 ** Z;
  const B = {north: 47.6257, south: 47.6135, west: -122.3284, east: -122.3116};

  const xOfLon = lon => (lon + 180) / 360 * WORLD;
  const yOfLat = lat => {
    const r = lat * Math.PI / 180;
    return (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * WORLD;
  };
  const OX = xOfLon(B.west);
  const OY = yOfLat(B.north);
  const W = xOfLon(B.east) - OX;
  const H = yOfLat(B.south) - OY;
  const px = (lon, lat) => [xOfLon(lon) - OX, yOfLat(lat) - OY];
  const mPerPx = 40075016.686 * Math.cos(47.62 * Math.PI / 180) / WORLD;

  const toLonLat = ([x, y]) => {
    const [constant, east, north] = globalThis.capitolHillResults.map_transform.coefficients;
    return [constant[0] + east[0] * x + north[0] * y,
      constant[1] + east[1] * x + north[1] * y];
  };

  // --- basemap -------------------------------------------------------------
  const tx0 = Math.floor(OX / TILE);
  const tx1 = Math.floor((OX + W) / TILE);
  const ty0 = Math.floor(OY / TILE);
  const ty1 = Math.floor((OY + H) / TILE);
  for (let ty = ty0; ty <= ty1; ty++) {
    for (let tx = tx0; tx <= tx1; tx++) {
      const img = new Image();
      img.alt = "";
      img.decoding = "async";
      img.width = TILE;
      img.height = TILE;
      img.style.left = (tx * TILE - OX) + "px";
      img.style.top = (ty * TILE - OY) + "px";
      img.addEventListener("error", () => { img.remove(); });
      img.src = `https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/${Z}/${ty}/${tx}`;
      tiles.append(img);
    }
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const el = (name, attrs, text) => {
    const node = document.createElementNS(svgNS, name);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text) node.textContent = text;
    return node;
  };

  // --- data ----------------------------------------------------------------
  const network = globalThis.capitolHillNetwork;
  const routing = globalThis.capitolHillRouting;
  const results = globalThis.capitolHillResults;

  if (!network || !routing || !results?.routes || !results.map_transform) {
    document.getElementById("view-note").textContent =
      "The map data could not be loaded. Reload the page to try again.";
    document.querySelectorAll("[data-mode]").forEach(button => { button.disabled = true; });
    return;
  }

  // Three street entrances. South and west sit on the network; north is only a
  // vertex of the station outline in OSM and needs an 11.7 m connector.
  const ENTRANCES = [
    {key: "south", node: "3969477752", name: "South entrance", short: "South exit", sub: "Denny & Nagle", lon: -122.320289, lat: 47.618659, dx: 13, dy: 18, dyMobile: -26, offset: 0},
    {key: "west", node: "3969477751", name: "West entrance", short: "West exit", sub: "Denny & Broadway", lon: -122.321036, lat: 47.618393, dx: -11, dy: -6, dyMobile: 30, anchor: "end", offset: -6},
    {key: "north", node: "3969477753", name: "North entrance", sub: "Broadway & John", lon: -122.320598, lat: 47.61978, dx: 13, dy: -12, offset: 6}
  ];
  const edgeById = new Map(network.edges.map(edge => [edge.id, edge]));
  const baseline = specification => specification.path ? {
    ...specification.path, edges: specification.path.edges.map(id => edgeById.get(id))
  } : null;
  const specifications = results.routes;
  const active = new Map(specifications.map(spec => [spec.key, baseline(spec)]));
  const position = id => toLonLat(network.nodes[id]);

  const places = [
    ...ENTRANCES.map(entrance => ({
      name: entrance.name, short: entrance.short, sub: entrance.sub, lon: position(entrance.node)[0], lat: position(entrance.node)[1],
      kind: "station", dx: entrance.dx, dy: entrance.dy, dyMobile: entrance.dyMobile, anchor: entrance.anchor
    })),
    {name: "Seattle Central College", short: "Seattle Central", sub: "Broadway Edison", lon: position(network.destination)[0], lat: position(network.destination)[1], kind: "place", dx: 12, dy: 22},
    {name: "Cal Anderson Park", sub: null, lon: position(specifications.find(s => s.key === "park").destination)[0], lat: position(specifications.find(s => s.key === "park").destination)[1], kind: "place", dx: 13, dy: -6},
    {name: "Capitol Hill Library", short: "Capitol Hill Library", sub: "Illustrative alignment", lon: position(specifications.find(s => s.key === "library").destination)[0], lat: position(specifications.find(s => s.key === "library").destination)[1], kind: "place", dx: 13, dy: -6}
  ];

  // --- render --------------------------------------------------------------
  function render() {
    const cw = map.clientWidth;
    const ch = map.clientHeight;
    if (!cw || !ch) return;
    const s = Math.max(cw / W, ch / H);
    const ox = (cw - W * s) / 2;
    const oy = (ch - H * s) / 2;

    tiles.style.transform = `translate(${ox}px, ${oy}px) scale(${s})`;
    overlay.style.width = (W * s) + "px";
    overlay.style.height = (H * s) + "px";
    overlay.style.left = ox + "px";
    overlay.style.top = oy + "px";
    overlay.setAttribute("viewBox", `0 0 ${W} ${H}`);

    const u = n => n / s;   // constant CSS pixels inside the scaled viewBox

    overlay.replaceChildren(
      el("title", {id: "map-title"}, "Wheelchair route prototype around Capitol Hill Station"),
      el("desc", {id: "map-desc"},
        "Cal Anderson Park, the Capitol Hill library, three station exits and Seattle Central College. The dashed library alignment is illustrative.")
    );

    // roads and footways
    if (network) {
      const roadPath = network.roads
        .flatMap(road => road.segments)
        .map(seg => "M" + seg.map(([x, y]) => {
          const [lon, lat] = toLonLat([x, y]);
          return px(lon, lat).map(n => n.toFixed(1)).join(",");
        }).join("L"))
        .join(" ");
      overlay.append(el("path", {d: roadPath, fill: "none", stroke: "#ded6c4", "stroke-width": u(7), "stroke-linecap": "round"}));

      const footPath = network.edges.map(edge => {
        const a = network.nodes[edge.a];
        const b = network.nodes[edge.b];
        const [alon, alat] = toLonLat(a);
        const [blon, blat] = toLonLat(b);
        const [ax, ay] = px(alon, alat);
        const [bx, by] = px(blon, blat);
        return `M${ax.toFixed(1)},${ay.toFixed(1)}L${bx.toFixed(1)},${by.toFixed(1)}`;
      }).join(" ");
      overlay.append(el("path", {d: footPath, fill: "none", stroke: "#6f8078", "stroke-width": u(1.3), opacity: ".9"}));
    }

    // every mapped crossing, coloured by what the evidence says
    if (network && results) {
      const stateOf = new Map(results.crossings.map(row => [row.way_id, row.state]));
      const byWay = new Map();
      for (const edge of network.edges) {
        if (!edge.crossing) continue;
        const [alon, alat] = toLonLat(network.nodes[edge.a]);
        const [blon, blat] = toLonLat(network.nodes[edge.b]);
        const [ax, ay] = px(alon, alat);
        const [bx, by] = px(blon, blat);
        if (!byWay.has(edge.way)) byWay.set(edge.way, []);
        byWay.get(edge.way).push([ax, ay], [bx, by]);
      }
      for (const [way, points] of byWay) {
        const state = stateOf.get(way) || "no_record";
        const paired = state === "assessed_present";
        const ambiguous = state === "shared_candidate" || state === "source_conflict";
        const colour = paired ? "#326a61" : ambiguous ? "#ae4b27" : "#6a745a";

        // orient the tick along the crossing itself: the longest chord of the way
        let a = points[0];
        let b = points[points.length - 1];
        let longest = -1;
        for (let i = 0; i < points.length; i += 1) {
          for (let j = i + 1; j < points.length; j += 1) {
            const d = Math.hypot(points[i][0] - points[j][0], points[i][1] - points[j][1]);
            if (d > longest) { longest = d; a = points[i]; b = points[j]; }
          }
        }
        const mx = (a[0] + b[0]) / 2;
        const my = (a[1] + b[1]) / 2;
        const angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
        const half = u(3.4);
        overlay.append(el("line", {
          x1: mx - Math.cos(angle) * half, y1: my - Math.sin(angle) * half,
          x2: mx + Math.cos(angle) * half, y2: my + Math.sin(angle) * half,
          stroke: colour, "stroke-width": u(2.5), "stroke-linecap": "round",
          "stroke-dasharray": ambiguous ? u(2) + " " + u(2) : "none"
        }));
      }
    }
    // Routes from each entrance use the same map projection.
    const drawn = (route, key, dashed = false) => {
      if (!route) return;
      const points = route.nodes.map(id => network.nodes[id]).map(toLonLat)
        .map(([lon, lat]) => px(lon, lat));
      const d = points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
      overlay.append(el("path", {d, class: "route-casing " + key,
        "stroke-width": u(8), "stroke-dasharray": dashed ? u(6) + " " + u(5) : "none"}));
      overlay.append(el("path", {d, class: "route route-" + key,
        "stroke-width": u(4.6), "stroke-dasharray": dashed ? u(6) + " " + u(5) : "none"}));
    };
    drawn(active.get("park"), "park");
    drawn(active.get("library"), "library", true);
    drawn(active.get("west"), "west");

    // places
    const narrow = map.clientWidth < 560;
    for (const place of places) {
      const [x, y] = px(place.lon, place.lat);
      const label = narrow && place.short ? place.short : place.name;
      const dy = narrow && place.dyMobile !== undefined ? place.dyMobile : place.dy;
      const showSub = Boolean(place.sub) && !narrow;
      const r = place.kind === "station" ? u(5.5) : u(4.5);
      overlay.append(el("circle", {cx: x, cy: y, r, class: `poi pin-${place.kind === "station" ? "station" : "place"}`, "stroke-width": u(2)}));

      const anchor = place.anchor === "end" ? "end" : "start";
      const dx = u(place.dx);
      const nameSize = u(12.5);
      const lineGap = u(13);
      const longest = Math.max(label.length, showSub ? place.sub.length : 0);
      const plateW = longest * nameSize * 0.56 + u(12);
      const plateH = nameSize + (showSub ? lineGap : 0) + u(9);
      const top = y + u(dy) - nameSize * 0.85 - u(4);
      const left = anchor === "end" ? x + dx - plateW + u(3) : x + dx - u(5);

      overlay.append(el("rect", {
        x: left, y: top, width: plateW, height: plateH, rx: u(4),
        fill: "#fffdf8", stroke: "#ded5c3", "stroke-width": u(1)
      }));
      overlay.append(el("text", {
        x: x + dx, y: y + u(dy), "text-anchor": anchor, class: "poi-label",
        style: `font-size:${nameSize}px;stroke-width:0`
      }, label));
      if (showSub) {
        overlay.append(el("text", {
          x: x + dx, y: y + u(dy + 13), "text-anchor": anchor, class: "poi-label sub",
          style: `font-size:${u(11)}px;stroke-width:0`
        }, place.sub));
      }
    }

    if (scaleBar) scaleBar.style.width = Math.round((100 / mPerPx) * s) + "px";
  }

  render();
  let frame = 0;
  window.addEventListener("resize", () => {
    window.cancelAnimationFrame?.(frame);
    frame = window.requestAnimationFrame?.(render);
  });

  const modeButtons = [...document.querySelectorAll("[data-mode]")];
  function setMode(mode) {
    for (const spec of specifications) {
      const path = spec.illustrative ? baseline(spec) : routing.makeRouter({
        ...network, origin: spec.origin, destination: spec.destination
      })(mode === "2" ? {assumption: "pessimistic", running: Infinity} : null);
      active.set(spec.key, path);
    }
    document.body.dataset.scene = mode;
    for (const button of modeButtons) {
      button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    }
    document.getElementById("view-note").textContent = mode === "2"
      ? "Routes recalculated with field checks required at crossings. The library illustration cannot be evaluated."
      : "Routes for a wheelchair-access assessment. The library alignment is illustrative.";
    const items = specifications.map(({key, title, exit, illustrative}) => {
      const way = active.get(key);
      const card = document.createElement("article");
      card.className = "walk " + key;
      const crossings = new Set(way?.edges.filter(edge => edge.crossing).map(edge => edge.way));
      const excluded = mode === "2" && !illustrative && !way;
      card.classList.toggle("excluded", excluded);
      const heading = document.createElement("h3");
      heading.textContent = title;
      const distance = document.createElement("strong");
      distance.textContent = way ? (illustrative ? "≈ " : "") + Math.round(way.metres) + " m" : "Unavailable";
      heading.append(distance);
      const detail = document.createElement("p");
      detail.textContent = exit + " · " + (illustrative ? "Illustrative alignment" : !way ? "Field-check requirement" :
        crossings.size === 1 ? "1 modeled crossing" : crossings.size + " modeled crossings");
      const state = document.createElement("small");
      state.textContent = !way ? "No modeled path meets this crossing rule" :
        illustrative ? "Illustration only. Crossing rule cannot be evaluated" :
        mode === "2" ? "Crossing rule met · wheelchair suitability unverified" : "Wheelchair suitability unverified";
      card.append(heading, detail, state);
      return card;
    });
    document.getElementById("walks").replaceChildren(...items);
    render();
  }

  const query = new URLSearchParams(location.search);
  for (const button of modeButtons) {
    button.addEventListener("click", () => setMode(button.dataset.mode));
  }
  setMode(query.get("scene") === "2" ? "2" : "1");
  for (const [id, key] of Object.entries({
    "count-total": "crossings", "count-field": "field_checked",
    "count-paired": "two_candidates", "count-ambiguous": "ambiguous"
  })) {
    if (results) document.getElementById(id).textContent = results.counts[key];
  }
})();
