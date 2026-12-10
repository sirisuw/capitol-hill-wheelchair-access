const assert = require("node:assert/strict");
require("../docs/assets/js/network.js");
require("../docs/assets/js/router.js");
require("../docs/assets/js/results.js");
const { makeRouter, crossingPasses, rampState } = globalThis.capitolHillRouting;
const graph = globalThis.capitolHillNetwork;
const results = globalThis.capitolHillResults;
const strict = { assumption: "pessimistic", running: 5 };
const sample = {
  nodes: { a: [0, 0], b: [8, 0], c: [4, 7] },
  origin: "a", destination: "b",
  edges: [
    { id: "crossing", way: "cross", a: "a", b: "b", metres: 5, crossing: true },
    { id: "detour1", a: "a", b: "c", metres: 8, crossing: false, grade: 0 },
    { id: "detour2", a: "c", b: "b", metres: 8, crossing: false, grade: 0 }
  ]
};
assert.equal(makeRouter(sample)().metres, 5);
assert.equal(makeRouter(sample)(strict).metres, 16);
assert.equal(makeRouter({ ...sample, destination: "missing" })(), null);
assert.equal(makeRouter({ ...sample, edges: [{ ...sample.edges[0], spur: true }] })(), null);
assert.equal(crossingPasses({ ramp: "raised", rampVerifiedPresent: true }, "optimistic"), false);
assert.equal(rampState({ rampVerifiedPresent: true, rampVerifiedAbsent: true }), "fieldAbsent");
for (const spec of results.routes) {
  const route = makeRouter({ ...graph, origin: spec.origin, destination: spec.destination })();
  if (spec.illustrative) {
    assert.equal(route, null);
    continue;
  }
  assert.ok(route);
  assert.ok(Math.abs(route.metres - spec.metrics.total_metres) < .051);
  assert.deepEqual(route.nodes, spec.path.nodes);
}
const library = results.routes.find(route => route.key === "library");
assert.ok(library.illustrative);
assert.ok(results.map_transform.max_error_m < .1);
assert.equal(makeRouter({ ...graph, origin: "3969477752", destination: "1708755559" })(strict), null);
console.log("Routing, detours, missing endpoints, illustrative paths, conflicts, SQL routes, and map fit passed.");
