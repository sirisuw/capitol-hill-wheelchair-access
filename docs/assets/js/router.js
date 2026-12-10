(() => {
  "use strict";

  // Evidence states. Only `fieldPresent` / `fieldAbsent` come from a field
  // check; today both are empty. Everything mapped is `listed` (a record exists,
  // unverified) or `noRecord` (nothing on file).
  const RAMP = {
    fieldPresent: "fieldPresent",
    listed: "listed",
    noRecord: "noRecord",
    fieldAbsent: "fieldAbsent"
  };

  const MEASURED = "measured";
  const ESTIMATED = "estimated";
  const NONE = "none";

  function gradeState(edge) {
    if (edge.gradeMeasured === true) return MEASURED;
    if (edge.grade != null) return ESTIMATED;
    return NONE;
  }

  function rampState(edge) {
    if (edge.rampVerifiedAbsent === true) return RAMP.fieldAbsent;
    if (edge.rampVerifiedPresent === true) return RAMP.fieldPresent;
    if (edge.ramp === "documented" || edge.ramp === "raised") return RAMP.listed;
    return RAMP.noRecord;
  }

  /** What a listed record actually claims: a lowered kerb, or a raised one. */
  function rampClaim(edge) {
    if (edge.rampVerifiedPresent === true) return "present";
    if (edge.rampVerifiedAbsent === true) return "absent";
    if (edge.ramp === "documented") return "lowered";
    if (edge.ramp === "raised") return "raised";
    return "none";
  }

  /**
   * A crossing passes only if its evidence allows it under the chosen
   * assumption. A record that says `raised` is a mapped barrier, so it blocks
   * under either assumption; "optimistic" means trusting a positive record or
   * no record, not ignoring a negative one.
   */
  function crossingPasses(edge, assumption) {
    const state = rampState(edge);
    if (state === RAMP.fieldAbsent) return false;
    if (edge.ramp === "raised") return false;
    if (state === RAMP.fieldPresent) return true;
    return assumption === "optimistic";
  }

  function rejection(edge, criteria) {
    if (edge.crossing) {
      return crossingPasses(edge, criteria.assumption) ? null : "not field-checked";
    }
    const state = gradeState(edge);
    if (state === NONE) return null; // unmeasured passes the grade screen, counted
    return Math.abs(edge.grade) <= criteria.running ? null : "street-grade estimate above the limit";
  }

  function makeRouter(network) {
    const adjacency = new Map(Object.keys(network.nodes).map(id => [id, []]));
    for (const edge of network.edges) {
      adjacency.get(edge.a).push([edge.b, edge]);
      adjacency.get(edge.b).push([edge.a, edge]);
    }

    function path(criteria = null) {
      if (!adjacency.has(network.origin) || !adjacency.has(network.destination)) return null;
      const allowed = edge => !edge.spur &&
        (criteria === null || rejection(edge, criteria) === null);

      const distance = new Map([[network.origin, 0]]);
      const frontier = new Set([network.origin]);
      const previous = new Map();
      while (frontier.size) {
        const current = [...frontier].reduce((a, b) => distance.get(a) <= distance.get(b) ? a : b);
        if (current === network.destination) break;
        frontier.delete(current);
        for (const [next, edge] of adjacency.get(current)) {
          const candidate = distance.get(current) + edge.metres;
          if (allowed(edge) && candidate < (distance.get(next) ?? Infinity)) {
            distance.set(next, candidate);
            previous.set(next, [current, edge]);
            frontier.add(next);
          }
        }
      }
      if (!distance.has(network.destination)) return null;
      const nodes = [network.destination];
      const edges = [];
      while (nodes.at(-1) !== network.origin) {
        const [prior, edge] = previous.get(nodes.at(-1));
        nodes.push(prior);
        edges.push(edge);
      }
      return {nodes: nodes.reverse(), edges: edges.reverse(), metres: distance.get(network.destination)};
    }

    return path;
  }

  function describe(route) {
    const links = route.edges.filter(edge => !edge.crossing);
    const sum = edges => edges.reduce((total, edge) => total + edge.metres, 0);
    const count = state => links.filter(edge => gradeState(edge) === state);
    const measured = count(MEASURED);
    const estimated = count(ESTIMATED);
    const unmeasured = count(NONE);
    const crossings = new Map(route.edges.filter(edge => edge.crossing).map(edge => [edge.way, edge]));
    const states = {fieldPresent: 0, listed: 0, noRecord: 0, fieldAbsent: 0};
    let lowered = 0;
    let raised = 0;
    for (const edge of crossings.values()) {
      states[rampState(edge)] += 1;
      if (rampClaim(edge) === "lowered") lowered += 1;
      if (rampClaim(edge) === "raised") raised += 1;
    }
    return {
      linkCount: links.length,
      walkMetres: sum(links),
      measured: measured.length,
      estimated: estimated.length,
      unmeasured: unmeasured.length,
      measuredMetres: sum(measured),
      estimatedMetres: sum(estimated),
      unmeasuredMetres: sum(unmeasured),
      steepest: estimated.length ? Math.max(...estimated.map(edge => Math.abs(edge.grade))) : null,
      crossings,
      states,
      lowered,
      raised
    };
  }

  /** Network-wide crossing ledger: the number that belongs in the argument. */
  function survey(network) {
    const ways = new Map();
    for (const edge of network.edges) {
      if (!edge.crossing) continue;
      if (!ways.has(edge.way)) ways.set(edge.way, []);
      ways.get(edge.way).push(edge);
    }
    const states = {fieldPresent: 0, listed: 0, noRecord: 0, fieldAbsent: 0};
    let lowered = 0;
    let raised = 0;
    for (const edges of ways.values()) {
      const edge = edges[0];
      states[rampState(edge)] += 1;
      if (rampClaim(edge) === "lowered") lowered += 1;
      if (rampClaim(edge) === "raised") raised += 1;
    }
    return {total: ways.size, states, lowered, raised};
  }

  function explain(route, criteria) {
    if (!route) return [];
    const seen = new Set();
    const out = [];
    for (const edge of route.edges) {
      const reason = rejection(edge, criteria);
      if (!reason) continue;
      const where = edge.crossing
        ? `crossing of ${edge.street || "the mapped street"}`
        : (edge.street || "an unmatched block");
      const text = `${where} (${reason})`;
      if (!seen.has(text)) {
        seen.add(text);
        out.push(text);
      }
    }
    return out;
  }

  globalThis.capitolHillRouting = {
    makeRouter, describe, explain, survey,
    gradeState, rampState, rampClaim, crossingPasses,
    RAMP
  };
})();
