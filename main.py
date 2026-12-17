"""Fastest maze shortest-path solver: gated packed-heap A* + bidirectional BFS.

Candidate selection (measured on the kit practice test and synthetic
open / random-wall / lattice / rooms / perfect / serpentine mazes up to
400x700, median of repeats):
- Whole-grid bitboard BFS (byte-spaced and packed-bit forms) was rejected:
  its cost grows with path length x grid size, so long corridors and
  perfect mazes blow the 1.9 s cap (the kit rules note the same failure).
- Plain and bidirectional byte-grid BFS are the reliable baseline
  (practice ~44 ms bidirectional vs ~54 ms plain locally).
- A* with the Manhattan heuristic expands only ~path-length cells on
  open, lattice, rooms and low-wall random mazes (1-13 ms where BFS
  needs 70-98 ms), but expands far more than BFS on dense random,
  perfect and serpentine mazes.  So A* runs only behind a wall-density
  gate (with a sampled-density + '##' adjacency gate that admits
  pillar lattices but rejects serpentines) and an expansion budget; on abort the same
  prepared grid falls through to bidirectional BFS, bounding the waste.
- The A* heap holds one packed int per entry (f, -g, cell), so heap
  comparisons are single-int compares in C and ties break toward the
  goal (largest g first).  f only ever stays or rises by 2 per step.
- Parsing is C-speed: one bytes.translate turns the raw block (newlines
  included, acting as the wall column that stops row wrap) into the
  visited/wall bytearray, with a wall row padded top and bottom so
  neighbour checks need no bounds tests.
Small mazes use plain level BFS, whose per-cell overhead is lowest.
"""
import os
import sys
from heapq import heappop, heappush

# '#' and '\n' -> 1 (wall), everything else ('.', 'S', 'E') -> 0 (open).
WALL = bytes(1 if i in (35, 10) else 0 for i in range(256))


def prep(block):
    """Return (seen, stride, start, goal) for one maze block.

    seen is the translated block with a wall row padded at both ends;
    stride is C+1 because the newline byte is the wall column.
    """
    nl = block.find(b"\n")
    w = (nl if nl >= 0 else len(block)) + 1
    seen = bytearray(b"\x01" * w)
    seen += block.translate(WALL)
    seen += b"\x01" * w
    return seen, w, w + block.find(b"S"), w + block.find(b"E")


def uni_bfs(seen, w, start, goal):
    seen[start] = 1
    q = [start]
    ap = q.append
    head = 0
    depth = 0
    while head < len(q):
        depth += 1
        end = len(q)
        while head < end:
            u = q[head]
            head += 1
            v = u - 1
            if not seen[v]:
                if v == goal:
                    return depth
                seen[v] = 1
                ap(v)
            v = u + 1
            if not seen[v]:
                if v == goal:
                    return depth
                seen[v] = 1
                ap(v)
            v = u - w
            if not seen[v]:
                if v == goal:
                    return depth
                seen[v] = 1
                ap(v)
            v = u + w
            if not seen[v]:
                if v == goal:
                    return depth
                seen[v] = 1
                ap(v)
    return -1


def bi_bfs(seen, w, start, goal):
    # seen values: 0 open, 1 wall, 2 reached from S, 3 reached from E.
    seen[start] = 2
    seen[goal] = 3
    qa = [start]
    qb = [goal]
    da = db = 0
    while qa and qb:
        if len(qa) <= len(qb):
            da += 1
            nxt = []
            ap = nxt.append
            for u in qa:
                v = u - 1
                x = seen[v]
                if x == 0:
                    seen[v] = 2
                    ap(v)
                elif x == 3:
                    return da + db
                v = u + 1
                x = seen[v]
                if x == 0:
                    seen[v] = 2
                    ap(v)
                elif x == 3:
                    return da + db
                v = u - w
                x = seen[v]
                if x == 0:
                    seen[v] = 2
                    ap(v)
                elif x == 3:
                    return da + db
                v = u + w
                x = seen[v]
                if x == 0:
                    seen[v] = 2
                    ap(v)
                elif x == 3:
                    return da + db
            qa = nxt
        else:
            db += 1
            nxt = []
            ap = nxt.append
            for u in qb:
                v = u - 1
                x = seen[v]
                if x == 0:
                    seen[v] = 3
                    ap(v)
                elif x == 2:
                    return da + db
                v = u + 1
                x = seen[v]
                if x == 0:
                    seen[v] = 3
                    ap(v)
                elif x == 2:
                    return da + db
                v = u - w
                x = seen[v]
                if x == 0:
                    seen[v] = 3
                    ap(v)
                elif x == 2:
                    return da + db
                v = u + w
                x = seen[v]
                if x == 0:
                    seen[v] = 3
                    ap(v)
                elif x == 2:
                    return da + db
            qb = nxt
    return -1


def astar(seen, w, start, goal, budget):
    """Packed-int heap A*; return distance, -1, or None on budget abort.

    Heap key packs (f, BIG-g, cell) into one int: cell and g are both
    below 2**20 for every maze inside the rules' 400,000-cell bound.
    seen (walls only) is left untouched so bi_bfs can reuse it on abort.
    """
    gr, gc = divmod(goal, w)
    sr, sc = divmod(start, w)
    manh = abs(gr - sr) + abs(gc - sc)
    g = [-1] * len(seen)
    g[start] = 0
    closed = bytearray(len(seen))
    heap = [(manh << 40) | (1 << 40) | start]
    exp = 0
    while heap:
        key = heappop(heap)
        u = key & 1048575
        if closed[u]:
            continue
        closed[u] = 1
        exp += 1
        if u == goal:
            return g[u]
        if exp > budget:
            return None
        ng = g[u] + 1
        f = key >> 40
        r, c = divmod(u, w)
        pack = ((1 << 20) - ng) << 20
        v = u - 1
        if not seen[v] and not closed[v] and (g[v] < 0 or ng < g[v]):
            g[v] = ng
            heappush(heap, ((f if c > gc else f + 2) << 40) | pack | v)
        v = u + 1
        if not seen[v] and not closed[v] and (g[v] < 0 or ng < g[v]):
            g[v] = ng
            heappush(heap, ((f if c < gc else f + 2) << 40) | pack | v)
        v = u - w
        if not seen[v] and not closed[v] and (g[v] < 0 or ng < g[v]):
            g[v] = ng
            heappush(heap, ((f if r > gr else f + 2) << 40) | pack | v)
        v = u + w
        if not seen[v] and not closed[v] and (g[v] < 0 or ng < g[v]):
            g[v] = ng
            heappush(heap, ((f if r < gr else f + 2) << 40) | pack | v)
    return -1


def solve_block(block):
    n = len(block)
    if n < 2500:
        seen, w, start, goal = prep(block)
        return uni_bfs(seen, w, start, goal)
    nl = block.find(b"\n")
    w = (nl if nl >= 0 else n) + 1
    # Sampled wall density: a full count() scan costs ~1 ms on a large
    # maze, more than the gate decision is worth.  An odd prime step
    # avoids aliasing with pillar lattices (period 2) and most strides.
    step = 41 if w % 37 == 0 else 37
    sample = block[::step]
    walls = sample.count(35)
    if walls == 0 and block.count(35) == 0:
        sr, sc = divmod(block.find(b"S"), w)
        gr, gc = divmod(block.find(b"E"), w)
        return abs(gr - sr) + abs(gc - sc)
    seen, w, start, goal = prep(block)
    # A* gate: low wall density, or pillar-lattice density with almost
    # no horizontally adjacent walls in spread segments (serpentines
    # and dense random walls fail the adjacency ratio).
    density = walls / len(sample)
    use_astar = density <= 0.23
    if not use_astar and density <= 0.31:
        seg_walls = seg_pairs = 0
        span = n // 8
        for off in range(0, n, span):
            seg = block[off:off + 1024]
            seg_walls += seg.count(35)
            seg_pairs += seg.count(b"##")
        use_astar = seg_pairs * 8 < seg_walls
    if use_astar:
        sr, sc = divmod(start, w)
        gr, gc = divmod(goal, w)
        manh = abs(gr - sr) + abs(gc - sc)
        ans = astar(seen, w, start, goal, max(12000, 12 * manh + 4000))
        if ans is not None:
            return ans
    return bi_bfs(seen, w, start, goal)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    in_path = out_path = None
    try:
        names = os.listdir(in_dir)
    except OSError:
        names = []
    for name in names:
        if name.endswith(".in"):
            in_path = os.path.join(in_dir, name)
            out_path = os.path.join(out_dir, name[:-3] + ".out")
            break
    if in_path is not None:
        with open(in_path, "rb") as fh:
            data = fh.read()
    else:
        data = sys.stdin.buffer.read()
    blocks = [b for b in data.split(b"\n\n") if b.strip(b"\n")]
    ans = [str(solve_block(b)) for b in blocks]
    if len(ans) != len(blocks) or not ans:
        sys.exit(1)
    text = "\n".join(ans) + "\n"
    if out_path is not None:
        os.makedirs(out_dir, exist_ok=True)
        with open(out_path, "wb") as fh:
            fh.write(text.encode())
        fh.close()
        os._exit(0)
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
