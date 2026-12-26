"""One-off helper: extract matrix (3) from page 2 of the Knuth DLX paper PDF.

The PDF text layer jumbles the matrix digits, so we cluster the digit words
by their y/x coordinates to reconstruct the 6x7 grid exactly.
"""
import pymupdf

PDF = "/Users/dextergomez/Library/Application Support/le-chat-desktop/code-attachments/cf82f776-047e-4053-8e8f-926d63c816fd/961cb133-1084-4d7b-b3f0-53e3b4ba74cc/60c93cdb-4cf8-4cb1-b7fd-15e92d3dde4d-0011047v1.pdf"

doc = pymupdf.open(PDF)


def extract_grid(page_index, label):
    page = doc[page_index]
    words = page.get_text("words")  # x0,y0,x1,y1,word,block,line,word_no
    digits = [w for w in words if w[4] in ("0", "1")]
    digits.sort(key=lambda w: (w[1], w[0]))
    rows = []
    for w in digits:
        y = (w[1] + w[3]) / 2
        for row in rows:
            if abs(row["y"] - y) < 3:
                row["words"].append(w)
                row["y"] = sum((x[1] + x[3]) / 2 for x in row["words"]) / len(row["words"])
                break
        else:
            rows.append({"y": y, "words": [w]})
    print(f"--- {label} (page index {page_index}): {len(rows)} digit rows ---")
    grid = []
    for r in rows:
        ws = sorted(r["words"], key=lambda w: w[0])
        line = "".join(w[4] for w in ws)
        xs = [round(w[0]) for w in ws]
        print(f"y={r['y']:.0f} n={len(ws)} xs={xs} bits={line}")
        grid.append(line)
    return grid


# Matrix (3) is on PDF page 2 (index 1); reduced matrix (4) on page 7 (index 6).
extract_grid(1, "matrix (3) region candidates")
extract_grid(6, "matrix (4) region candidates")
