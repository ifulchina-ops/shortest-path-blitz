import os
from heapq import heappush, heappop

INF = 1 << 62
WMASK = (1 << 40) - 1  # weights are at most 10^12 < 2^40


def main():
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as f:
        data = f.read()

    nums = list(map(int, data.split()))
    n, m, q = nums[0], nums[1], nums[2]
    shift = 15 if n <= 32768 else n.bit_length()
    vmask = (1 << shift) - 1

    # Forward adjacency, edges packed as (v << 40) | w. Self-loops dropped:
    # with non-negative weights they can never improve a shortest path.
    adj = [[] for _ in range(n)]
    p = 3
    for _ in range(m):
        u = nums[p]
        v = nums[p + 1]
        w = nums[p + 2]
        p += 3
        if u != v:
            adj[u].append((v << 40) | w)

    # Group queries by source; answer s == t immediately.
    ans = [0] * q
    groups = {}
    for qi in range(q):
        s = nums[p]
        t = nums[p + 1]
        p += 2
        if s == t:
            ans[qi] = 0
        elif s in groups:
            groups[s].append((t, qi))
        else:
            groups[s] = [(t, qi)]

    hp = heappush
    hpop = heappop
    dist = [INF] * n
    stamp = [0] * n
    cur = 0
    tmark = bytearray(n)
    radj = None
    dist_b = None
    stamp_b = None

    for s, targets in groups.items():
        need = {}
        for t, qi in targets:
            if t in need:
                need[t].append(qi)
            else:
                need[t] = [qi]

        if len(need) <= 2:
            # Few targets: bidirectional Dijkstra per target.
            if radj is None:
                radj = [[] for _ in range(n)]
                for u in range(n):
                    for e in adj[u]:
                        radj[e >> 40].append((u << 40) | (e & WMASK))
                dist_b = [INF] * n
                stamp_b = [0] * n
            for t, lst in need.items():
                cur += 1
                stamp[s] = cur
                dist[s] = 0
                stamp_b[t] = cur
                dist_b[t] = 0
                hf = [s]
                hb = [t]
                mu = INF
                pops_f = 0
                pops_b = 0
                while hf and hb:
                    if (hf[0] >> shift) + (hb[0] >> shift) >= mu:
                        break
                    # The tests bound forward reach, not reverse reach: if the
                    # backward frontier is doing far more work than the forward
                    # one, stop expanding it and finish forward-only (the
                    # forward state and mu stay valid).
                    if pops_b > 256 and pops_b > 3 * pops_f + 128:
                        break
                    if hf[0] <= hb[0]:
                        pops_f += 1
                        pk = hpop(hf)
                        d = pk >> shift
                        u = pk & vmask
                        if d != dist[u]:
                            continue
                        if stamp_b[u] == cur:
                            cand = d + dist_b[u]
                            if cand < mu:
                                mu = cand
                        for e in adj[u]:
                            v = e >> 40
                            nd = d + (e & WMASK)
                            if stamp_b[v] == cur:
                                cand = nd + dist_b[v]
                                if cand < mu:
                                    mu = cand
                            if stamp[v] != cur:
                                stamp[v] = cur
                                dist[v] = nd
                                hp(hf, (nd << shift) | v)
                            elif nd < dist[v]:
                                dist[v] = nd
                                hp(hf, (nd << shift) | v)
                    else:
                        pops_b += 1
                        pk = hpop(hb)
                        d = pk >> shift
                        u = pk & vmask
                        if d != dist_b[u]:
                            continue
                        if stamp[u] == cur:
                            cand = d + dist[u]
                            if cand < mu:
                                mu = cand
                        for e in radj[u]:
                            v = e >> 40
                            nd = d + (e & WMASK)
                            if stamp[v] == cur:
                                cand = nd + dist[v]
                                if cand < mu:
                                    mu = cand
                            if stamp_b[v] != cur:
                                stamp_b[v] = cur
                                dist_b[v] = nd
                                hp(hb, (nd << shift) | v)
                            elif nd < dist_b[v]:
                                dist_b[v] = nd
                                hp(hb, (nd << shift) | v)
                # Forward-only finish (no-op when mu is already proven):
                # any s-t path through an unsettled forward node costs at
                # least the heap top, so stop once the top reaches mu.
                while hf and (hf[0] >> shift) < mu:
                    pk = hpop(hf)
                    d = pk >> shift
                    u = pk & vmask
                    if d != dist[u]:
                        continue
                    if u == t:
                        mu = d
                        break
                    for e in adj[u]:
                        v = e >> 40
                        nd = d + (e & WMASK)
                        if stamp_b[v] == cur:
                            cand = nd + dist_b[v]
                            if cand < mu:
                                mu = cand
                        if stamp[v] != cur:
                            stamp[v] = cur
                            dist[v] = nd
                            hp(hf, (nd << shift) | v)
                        elif nd < dist[v]:
                            dist[v] = nd
                            hp(hf, (nd << shift) | v)
                r = mu if mu != INF else -1
                for qi in lst:
                    ans[qi] = r
            continue

        # Many targets: one forward Dijkstra, stop when all targets settle.
        for t in need:
            tmark[t] = 1
        rem = len(need)
        cur += 1
        stamp[s] = cur
        dist[s] = 0
        heap = [s]
        while heap:
            pk = hpop(heap)
            d = pk >> shift
            u = pk & vmask
            if d != dist[u]:
                continue
            if tmark[u]:
                tmark[u] = 0
                for qi in need.pop(u):
                    ans[qi] = d
                rem -= 1
                if rem == 0:
                    break
            for e in adj[u]:
                v = e >> 40
                nd = d + (e & WMASK)
                if stamp[v] != cur:
                    stamp[v] = cur
                    dist[v] = nd
                    hp(heap, (nd << shift) | v)
                elif nd < dist[v]:
                    dist[v] = nd
                    hp(heap, (nd << shift) | v)
        for t, lst in need.items():
            tmark[t] = 0
            for qi in lst:
                ans[qi] = -1

    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open("/output/" + out_name, "w") as f:
        f.write("\n".join(map(str, ans)))
        if q:
            f.write("\n")


if __name__ == "__main__":
    main()
