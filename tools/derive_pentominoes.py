#!/usr/bin/env python3
"""Derive the 12 free pentominoes by enumeration and identify N by elimination.

Enumerates all fixed pentominoes (should be 63), groups them under the
diamond group D4 (rotations + reflection) into the 12 free pentominoes,
matches 11 known shapes, and prints the remaining shape as N.
"""

def normalize(cells):
    mr = min(r for r, c in cells)
    mc = min(c for r, c in cells)
    return frozenset((r - mr, c - mc) for r, c in cells)


def rotate90(cells):
    return frozenset((c, -r) for r, c in cells)


def mirror(cells):
    return frozenset((r, -c) for r, c in cells)


def d4(cells):
    """All distinct normalized images under rotation+reflection."""
    out = set()
    cur = cells
    for _ in range(2):
        for _ in range(4):
            out.add(normalize(cur))
            cur = rotate90(cur)
        cur = mirror(cur)
    return out


def canonical(cells):
    return min(tuple(sorted(s)) for s in d4(cells))


def show(cells):
    h = max(r for r, c in cells) + 1
    w = max(c for r, c in cells) + 1
    return "\n".join(
        "".join("#" if (r, c) in cells else "." for c in range(w))
        for r in range(h)
    )


# Enumerate all fixed pentominoes by cell expansion.
fixed = {frozenset({(0, 0)})}
for _ in range(4):
    new = set()
    for shape in fixed:
        for r, c in shape:
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = (r + dr, c + dc)
                if p not in shape:
                    new.add(normalize(shape | {p}))
    fixed = new
print(f"fixed pentominoes: {len(fixed)} (expect 63)")

groups = {}
for shape in fixed:
    groups.setdefault(canonical(shape), set()).add(shape)
print(f"free pentominoes: {len(groups)} (expect 12)")
print(f"one-sided pentominoes: {sum(len({normalize(s) for s in d4(shape) if True}) and len(d4(shape)) and 0 or 0 for shape in [])}")  # placeholder

# Count one-sided (rotations only, reflections distinct).
def rotations(cells):
    out = set()
    cur = cells
    for _ in range(4):
        out.add(normalize(cur))
        cur = rotate90(cur)
    return out


one_sided = set()
for members in groups.values():
    rep = next(iter(members))
    one_sided |= rotations(rep)
    # mirror image rotations, if distinct
    one_sided |= rotations(mirror(rep))
print(f"one-sided pentominoes: {len(one_sided)} (expect 18)")

KNOWN = {
    "F": {(0, 1), (0, 2), (1, 0), (1, 1), (2, 1)},
    "I": {(0, 0), (0, 1), (0, 2), (0, 3), (0, 4)},
    "L": {(0, 0), (1, 0), (2, 0), (3, 0), (3, 1)},
    "P": {(0, 0), (0, 1), (1, 0), (1, 1), (2, 0)},
    "T": {(0, 0), (0, 1), (0, 2), (1, 1), (2, 1)},
    "U": {(0, 0), (0, 2), (1, 0), (1, 1), (1, 2)},
    "V": {(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)},
    "W": {(0, 0), (1, 0), (1, 1), (2, 1), (2, 2)},
    "X": {(0, 1), (1, 0), (1, 1), (1, 2), (2, 1)},
    "Y": {(0, 0), (0, 1), (0, 2), (0, 3), (1, 1)},
    "Z": {(0, 0), (0, 1), (1, 1), (2, 1), (2, 2)},
}

matched = {}
for name, shape in KNOWN.items():
    key = canonical(shape)
    if key in matched:
        print(f"WARNING: {name} duplicates {matched[key]}!")
    matched[key] = name
    print(f"{name}: matched a free pentomino, orientations={len(d4(shape))}")

remaining = [k for k in groups if k not in matched]
print(f"\nunmatched free pentominoes: {len(remaining)}")
for key in remaining:
    rep = next(iter(groups[key]))
    print("N candidate (one representative):")
    print(show(rep))
    print(f"orientations: {len(d4(rep))}")
