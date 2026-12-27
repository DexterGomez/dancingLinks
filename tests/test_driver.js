// Test driver — appended to the player script by test_player.js and eval'd
// in the same scope. Expects globalThis.TEST_SPECS (the problem specs served
// by the fetch stub) and drives the player through each of them.
;(async function runTests() {
  const out = [];
  await init();
  for (const spec of globalThis.TEST_SPECS) {
    await loadProblem(spec, "S");
    const prob = P;
    const pi = globalThis.TEST_SPECS.indexOf(spec);
    if (/pentomino|queens/i.test(prob.name) && !prob.board)
      throw new Error("p" + pi + ": " + prob.name + " is missing board metadata");
    // 1) incremental replay with pre-condition checks
    reset();
    let solEvents = 0;
    const snapshots = {};
    const stride = Math.max(97, Math.floor(prob.events.length / 200));
    for (let k = 0; k < prob.events.length; k++) {
      const ev = prob.events[k];
      if (ev.t === "cover" && S.covered.has(ev.c))
        throw new Error("p" + pi + " ev" + k + ": cover of already-covered col " + ev.c);
      if (ev.t === "uncover" && !S.covered.has(ev.c))
        throw new Error("p" + pi + " ev" + k + ": uncover of non-covered col " + ev.c);
      if (ev.t === "deselect") {
        const top = S.stack[S.stack.length - 1];
        if (!top || top.r !== ev.r)
          throw new Error("p" + pi + " ev" + k + ": deselect row " + ev.r +
                          " but stack top is " + (top && top.r));
      }
      if (ev.t === "select" && S.stack.some(s => s.r === ev.r))
        throw new Error("p" + pi + " ev" + k + ": select of row " + ev.r + " already in stack");
      applyEvent(ev);
      // Geometric invariant (board problems): placed pieces never overlap,
      // and at a solution they tile exactly the non-vacant cells.
      if (prob.board && prob.board.kind === "tiling" && (ev.t === "select" || ev.t === "solution")) {
        const n = prob.board.size;
        const seen = new Set();
        for (const s of S.stack) {
          const row = prob.rows[s.r];
          for (const c of row.slice(1)) {
            const rc = prob.board.cellCoords[c - 12];
            const key = rc[0] * n + rc[1];
            if (seen.has(key))
              throw new Error("p" + pi + " ev" + k + ": overlapping pieces at cell " + key);
            seen.add(key);
          }
        }
        if (ev.t === "solution") {
          const vacant = new Set(prob.board.vacant.map(([r, c]) => r * n + c));
          const total = n * n - prob.board.vacant.length;
          if (seen.size !== total)
            throw new Error("p" + pi + " ev" + k + ": solution covers " + seen.size +
                            " cells, expected " + total);
          for (const key of seen)
            if (vacant.has(key))
              throw new Error("p" + pi + " ev" + k + ": piece on vacant cell " + key);
        }
      }
      // N-queens invariant: queens in the partial solution never attack
      // each other; a solution has exactly N non-attacking queens.
      if (prob.board && prob.board.kind === "queens" && (ev.t === "select" || ev.t === "solution")) {
        const n = prob.board.size;
        const ranks = new Set(), files = new Set(), diagA = new Set(), diagB = new Set();
        for (const s of S.stack) {
          const [r, c] = prob.board.placements[s.r];
          if (ranks.has(r) || files.has(c) || diagA.has(r + c) || diagB.has(n - 1 - r + c))
            throw new Error("p" + pi + " ev" + k + ": attacking queens at (" + r + "," + c + ")");
          ranks.add(r); files.add(c); diagA.add(r + c); diagB.add(n - 1 - r + c);
        }
        if (ev.t === "solution" && S.stack.length !== n)
          throw new Error("p" + pi + " ev" + k + ": solution has " + S.stack.length +
                          " queens, expected " + n);
      }
      if (ev.t === "solution") {
        solEvents++;
        for (let c = 0; c < prob.primaryCount; c++)
          if (!S.covered.has(c))
            throw new Error("p" + pi + " ev" + k + ": solution but primary col " + c + " not covered");
        const stackRows = S.stack.map(s => s.r).sort((a, b) => a - b);
        const expect = prob.solutions[ev.k - 1].slice().sort((a, b) => a - b);
        if (JSON.stringify(stackRows) !== JSON.stringify(expect))
          throw new Error("p" + pi + " ev" + k + ": stack " + stackRows + " != solution " + expect);
        if (S.found.size !== ev.k)
          throw new Error("p" + pi + " ev" + k + ": found=" + S.found.size + " != k=" + ev.k);
      }
      if (k % stride === 0)
        snapshots[k] = JSON.stringify([ [...S.covered].sort((a, b) => a - b),
                                        S.stack.map(s => s.r), S.depth, S.updates, S.nodes ]);
    }
    // 2) seek() must agree with incremental replay
    for (const k of Object.keys(snapshots)) {
      seek(+k);
      const now = JSON.stringify([ [...S.covered].sort((a, b) => a - b),
                                   S.stack.map(s => s.r), S.depth, S.updates, S.nodes ]);
      if (now !== snapshots[k])
        throw new Error("p" + pi + ": seek(" + k + ") disagrees with incremental replay");
    }
    // 3) final state fully restored
    seek(prob.events.length - 1);
    if (S.covered.size !== 0) throw new Error("p" + pi + ": covered not empty at end");
    if (S.stack.length !== 0) throw new Error("p" + pi + ": stack not empty at end");
    if (S.found.size !== prob.solutions.length)
      throw new Error("p" + pi + ": found " + S.found.size + " != " + prob.solutions.length + " solutions");
    if (solEvents !== prob.solutions.length)
      throw new Error("p" + pi + ": " + solEvents + " solution events != " + prob.solutions.length);
    if (S.updates !== prob.stats.updates || S.nodes !== prob.stats.nodes)
      throw new Error("p" + pi + ": final counters mismatch");
    out.push("ok — " + prob.name + ": " + prob.events.length + " events, " +
             solEvents + " solution(s) verified");
  }
  console.log(out.join("\n"));
  console.log("ALL PLAYER LOGIC TESTS PASSED");
})();
