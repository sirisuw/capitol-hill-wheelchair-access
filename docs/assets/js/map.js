(() => {
  "use strict";

  const map = document.getElementById("map");
  const tiles = document.getElementById("tiles");
  const overlay = document.getElementById("overlay");
  const scaleBar = document.getElementById("scale-bar");
  const gradeToggle = document.getElementById("show-grades");
  const gradeDetail = document.getElementById("grade-detail");
  const resetMap = document.getElementById("reset-map");
  const crossingDetail = document.getElementById("crossing-detail");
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
    document.querySelectorAll("[data-mode], #show-grades").forEach(button => { button.disabled = true; });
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
  const point = id => px(...position(id));
  const crossingsByWay = new Map(results.crossings.map(row => [row.way_id, row]));
  const crossingLabels = {
    assessed_present: "Two distinct ramp candidates",
    shared_candidate: "Both ends match the same inventory record",
    source_conflict: "SDOT inventory and OSM kerb tags conflict",
    osm_listed: "OSM lists lowered or flush kerbs",
    osm_raised: "OSM lists a raised kerb",
    assessed_absent: "Inventory indicates no ramp",
    partial_evidence: "Partial inventory evidence",
    no_record: "No inventory record"
  };
  let selectedCrossing = null;
  const gradePrompt = "Select a link to see its estimated grade. Values are street-block estimates.";
  let focusedRoute = null;
  let selectedGrade = null;

  function gradeBand(grade) {
    if (!Number.isFinite(grade)) return "unknown";
    if (Math.abs(grade) < 5) return "low";
    return Math.abs(grade) < 8 ? "mid" : "high";
  }

  function gradeLabel(grade) {
    return Number.isFinite(grade) ? Math.abs(grade).toFixed(1) + "%" : "unknown";
  }

  const places = [
    ...ENTRANCES.map(entrance => ({
      key: entrance.key, name: entrance.name, short: entrance.short, sub: entrance.sub, lon: position(entrance.node)[0], lat: position(entrance.node)[1],
      kind: "station", dx: entrance.dx, dy: entrance.dy, dyMobile: entrance.dyMobile, anchor: entrance.anchor
    })),
    {key: "west", name: "Seattle Central College", short: "Seattle Central", sub: "Broadway Edison", lon: position(network.destination)[0], lat: position(network.destination)[1], kind: "place", dx: 12, dy: 22},
    {key: "park", name: "Cal Anderson Park", sub: null, lon: position(specifications.find(s => s.key === "park").destination)[0], lat: position(specifications.find(s => s.key === "park").destination)[1], kind: "place", dx: 13, dy: -6},
    {key: "library", name: "Capitol Hill Library", short: "Capitol Hill Library", sub: "Illustrative alignment", lon: position(specifications.find(s => s.key === "library").destination)[0], lat: position(specifications.find(s => s.key === "library").destination)[1], kind: "place", dx: 13, dy: -6}
  ];

  // --- render --------------------------------------------------------------
  function render() {
    const cw = map.clientWidth;
    const ch = map.clientHeight;
    if (!cw || !ch) return;
    let s = Math.max(cw / W, ch / H);
    let centerX = W / 2;
    let centerY = H / 2;
    const focusPath = focusedRoute && active.get(focusedRoute);
    if (focusPath) {
      const points = focusPath.nodes.map(point);
      const xs = points.map(([x]) => x);
      const ys = points.map(([, y]) => y);
      const minX = Math.min(...xs), maxX = Math.max(...xs);
      const minY = Math.min(...ys), maxY = Math.max(...ys);
      const fit = Math.min((cw - 86) / Math.max(1, maxX - minX),
        (ch - 90) / Math.max(1, maxY - minY));
      s = Math.min(s * 2, Math.max(s, fit));
      centerX = (minX + maxX) / 2;
      centerY = (minY + maxY) / 2;
    }
    const ox = cw / 2 - centerX * s;
    const oy = ch / 2 - centerY * s;
    const showGrade = gradeToggle.checked;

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
        (focusedRoute ? "Focused on " + specifications.find(spec => spec.key === focusedRoute).title + ". " : "") +
        (showGrade ? "Colored links show estimated street grade. " : "Crossing symbols show inventory evidence. ") +
        "The dashed library alignment is illustrative.")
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

      if (!showGrade) {
        const footPath = network.edges.map(edgePath).join(" ");
        overlay.append(el("path", {d: footPath, fill: "none", stroke: "#6f8078", "stroke-width": u(1.3), opacity: ".82"}));
      }
    }

    // every mapped crossing, coloured by what the evidence says
    if (!showGrade) {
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
        const state = crossingsByWay.get(way)?.state || "no_record";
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
        const half = u(way === selectedCrossing ? 6 : 3.8);
        const line = {
          x1: mx - Math.cos(angle) * half, y1: my - Math.sin(angle) * half,
          x2: mx + Math.cos(angle) * half, y2: my + Math.sin(angle) * half
        };
        overlay.append(el("line", {
          ...line, stroke: colour, "stroke-width": u(way === selectedCrossing ? 4 : 2.8),
          "stroke-linecap": "round", "stroke-dasharray": ambiguous ? u(2) + " " + u(2) : "none"
        }));
        overlay.append(el("line", {
          ...line, class: "crossing-hit", "data-crossing-way": way, "stroke-width": u(16)
        }));
      }
    }
    // Routes from each entrance use the same map projection.
    const drawn = (route, key, dashed = false) => {
      if (!route || (focusedRoute && key !== focusedRoute)) return;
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

    if (showGrade) {
      const strokes = el("g", {class: "grade-strokes"});
      const hits = el("g", {class: "grade-hits", "aria-hidden": "true"});
      for (const edge of network.edges) {
        if (edge.crossing) continue;
        const band = gradeBand(edge.grade);
        const d = edgePath(edge);
        strokes.append(el("path", {
          d, class: "grade-line grade-" + band,
          "stroke-width": u(edge.id === selectedGrade ? 5 : band === "unknown" ? 1.45 : 2.5),
          "stroke-dasharray": band === "unknown" ? u(2) + " " + u(3) : "none"
        }));
        hits.append(el("path", {d, class: "grade-hit", "data-grade-edge": edge.id, "stroke-width": u(12)}));
      }
      overlay.append(strokes, hits);
    }

    // places
    const narrow = map.clientWidth < 560;
    for (const place of places) {
      const key = place.kind === "station" && place.key === "south" ? "park" :
        place.kind === "station" && place.key === "north" ? "library" : place.key;
      if (focusedRoute && key !== focusedRoute) continue;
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
      const desiredLeft = anchor === "end" ? x + dx - plateW + u(3) : x + dx - u(5);
      const left = Math.max(u(4 - ox), Math.min(desiredLeft, u(cw - ox - 4) - plateW));
      const labelX = x + dx + left - desiredLeft;

      overlay.append(el("rect", {
        x: left, y: top, width: plateW, height: plateH, rx: u(4),
        fill: "#fffdf8", stroke: "#ded5c3", "stroke-width": u(1)
      }));
      overlay.append(el("text", {
        x: labelX, y: y + u(dy), "text-anchor": anchor, class: "poi-label",
        style: `font-size:${nameSize}px;stroke-width:0`
      }, label));
      if (showSub) {
        overlay.append(el("text", {
          x: labelX, y: y + u(dy + 13), "text-anchor": anchor, class: "poi-label sub",
          style: `font-size:${u(11)}px;stroke-width:0`
        }, place.sub));
      }
    }

    if (scaleBar) scaleBar.style.width = Math.round((100 / mPerPx) * s) + "px";
  }

  function edgePath(edge) {
    const a = point(edge.a).map(n => n.toFixed(1)).join(",");
    const b = point(edge.b).map(n => n.toFixed(1)).join(",");
    return "M" + a + "L" + b;
  }

  function focusRoute(key) {
    focusedRoute = key;
    map.dataset.focused = key || "";
    resetMap.disabled = !key;
    for (const button of document.querySelectorAll("[data-route]")) {
      const selected = key === button.dataset.route;
      button.setAttribute("aria-pressed", String(selected));
      button.textContent = selected ? "Focused on map" : "Focus on map";
    }
    render();
  }

  gradeToggle.addEventListener("change", () => {
    document.getElementById("crossing-panel").hidden = gradeToggle.checked;
    document.getElementById("grade-panel").hidden = !gradeToggle.checked;
    selectedGrade = null;
    gradeDetail.textContent = gradePrompt;
    render();
  });
  overlay.addEventListener("click", event => {
    const edge = edgeById.get(event.target.dataset.gradeEdge);
    const crossing = crossingsByWay.get(event.target.dataset.crossingWay);
    if (gradeToggle.checked && edge) {
      selectedGrade = edge.id;
      gradeDetail.textContent = (edge.street || "Network link") +
        " · Estimated grade " + gradeLabel(edge.grade) + " · " + Math.round(edge.metres) + " m link";
      render();
    } else if (!gradeToggle.checked && crossing) {
      selectedCrossing = crossing.way_id;
      const records = crossing.ends.filter(end => end.metres !== null)
        .map(end => end.role + ": " + end.metres + " m to inventory match");
      crossingDetail.textContent = crossingLabels[crossing.state] +
        " · " + (records.join(" · ") || "No nearby inventory match");
      render();
    }
  });
  resetMap.addEventListener("click", () => {
    focusRoute(null);
    document.querySelector("[data-route]:enabled")?.focus();
  });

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
      if (way) {
        const links = way.edges.filter(edge => !edge.crossing);
        const measured = links.filter(edge => Number.isFinite(edge.grade));
        const grade = document.createElement("p");
        grade.className = "walk-grade";
        const maxGrade = measured.reduce((high, edge) => Math.max(high, Math.abs(edge.grade)), 0);
        grade.textContent = measured.length ?
          "Estimated grade up to " + gradeLabel(maxGrade) + " · " + measured.length + " of " + links.length + " links have estimates" :
          "Estimated grade unknown" + (links.length ? " on all " + links.length + " links" : "");
        const focus = document.createElement("button");
        focus.type = "button";
        focus.className = "focus-route";
        focus.dataset.route = key;
        focus.setAttribute("aria-label", "Focus map on " + title);
        focus.addEventListener("click", () => {
          focusRoute(focusedRoute === key ? null : key);
          if (window.matchMedia("(max-width: 820px)").matches) map.scrollIntoView({block: "nearest"});
        });
        card.append(grade, focus);
      }
      return card;
    });
    document.getElementById("walks").replaceChildren(...items);
    focusRoute(focusedRoute && active.get(focusedRoute) ? focusedRoute : null);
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
