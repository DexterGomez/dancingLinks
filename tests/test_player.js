#!/usr/bin/env node
/*
 * test_player.js — Functional test of the webapp frontend
 * (webapp/static/player.js).
 *
 * Runs the player script in Node with a stub DOM and a stub fetch() that
 * serves the JSON fixtures in tests/fixtures/ (same response shapes as the
 * /api/problems and /api/trace endpoints). Then drives the player through
 * every event of every fixture problem via test_driver.js, checking
 * invariants: cover/uncover balance, solution states, seek() consistency,
 * geometric validity (non-overlapping tilings, non-attacking queens), and
 * full state restoration at the end of each trace.
 *
 * Usage: node tests/test_player.js
 */
"use strict";
const fs = require("fs");
const path = require("path");

const FIXTURES = path.join(__dirname, "fixtures");
const apiProblems = JSON.parse(
  fs.readFileSync(path.join(FIXTURES, "api_problems.json"), "utf8"));
const traces = {};
for (const spec of ["matrix3", "queens:4"]) {
  const file = "trace_" + spec.replace(":", "_") + "_S.json";
  traces[spec + "|S"] = JSON.parse(fs.readFileSync(path.join(FIXTURES, file), "utf8"));
}
globalThis.TEST_SPECS = Object.keys(traces).map(k => k.split("|")[0]);

function jsonResponse(obj, status = 200) {
  return { ok: status < 400, status, json: async () => obj };
}
global.fetch = async (url) => {
  const u = new URL(url, "http://localhost");
  if (u.pathname === "/api/problems") return jsonResponse(apiProblems);
  if (u.pathname === "/api/trace") {
    const key = u.searchParams.get("problem") + "|" +
                (u.searchParams.get("heuristic") || "S");
    if (traces[key]) return jsonResponse(traces[key]);
    return jsonResponse({ error: "unknown problem" }, 404);
  }
  return jsonResponse({ error: "not found" }, 404);
};

// ---- minimal DOM stub: absorbs all reads/writes/calls ----
function anyEl() {
  const fn = function () {};
  return new Proxy(fn, {
    get(t, prop) {
      if (prop === "style" || prop === "dataset") return {};
      if (prop === "classList") return { toggle() {}, add() {}, remove() {} };
      if (prop === "value") return 30;
      if (prop === "tagName") return "DIV";
      if (prop === "clientHeight") return 600;
      if (prop === "clientWidth") return 900;
      if (prop === "offsetHeight") return 34;
      if (prop === "scrollTop" || prop === "scrollLeft") return 0;
      return anyEl();
    },
    set() { return true; },
    apply() { return anyEl(); },
  });
}
global.document = {
  getElementById: () => anyEl(),
  createElement: () => anyEl(),
  querySelectorAll: () => [],
  addEventListener() {},
};
global.location = { hash: "" };
global.history = { replaceState() {} };

// ---- run the player + test driver in the same scope ----
const player = fs.readFileSync(
  path.join(__dirname, "..", "webapp", "static", "player.js"), "utf8");
const driver = fs.readFileSync(path.join(__dirname, "test_driver.js"), "utf8");
eval(player + "\n" + driver);
