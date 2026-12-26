#!/usr/bin/env node
/*
 * test_player.js — Functional test of the visualizer's replay logic.
 *
 * Extracts the embedded <script> from a generated HTML file, runs it in
 * Node with a stub DOM, appends test_driver.js, and drives the player
 * through every event of every problem, checking invariants:
 *   - cover is never applied to an already-covered column (and vice versa)
 *   - deselect always pops the row that was selected
 *   - at every solution event: all primary columns are covered and the
 *     partial-solution stack equals the recorded solution
 *   - seek(k) (reset + replay) agrees with incremental replay
 *   - at the end of the trace the structure is fully restored
 *
 * Usage: node test_player.js out/dancing-links.html
 */
"use strict";
const fs = require("fs");
const path = require("path");

const htmlPath = process.argv[2] || "out/dancing-links.html";
const html = fs.readFileSync(htmlPath, "utf8");
const m = html.match(/<script>([\s\S]*)<\/script>/);
if (!m) { console.error("no <script> found in " + htmlPath); process.exit(1); }

const driver = fs.readFileSync(path.join(__dirname, "test_driver.js"), "utf8");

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

eval(m[1] + "\n" + driver);
