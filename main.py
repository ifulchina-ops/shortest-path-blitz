import gc
import os
import _json
from heapq import heappush, heappop

gc.disable()

INF = 1 << 62
INFPK = INF << 15
VMASK = 32767  # node ids fit in 15 bits (N <= 25000)
_TABLE = bytes.maketrans(b" \n", b",,")
_BOM = b"\xef\xbb\xbf"


def _reject(_token):
    raise ValueError(_token)


class _Ctx:
    pass


_ctx = _Ctx()
_ctx.object_hook = None
_ctx.object_pairs_hook = None
_ctx.parse_int = int
_ctx.parse_float = _reject
_ctx.parse_constant = _reject
_ctx.memo = {}
_ctx.strict = True
_scan = _json.make_scanner(_ctx)


def _parse(data):
    # Fast path: turn the whitespace-separated integers into a JSON array
    # and let the C scanner build the int list. The input format (single
    # spaces, LF line ends, no leading zeros) makes this exact; any
    # deviation raises and falls back to the plain split parse.
    if data.startswith(_BOM):
        data = data[3:]
    try:
        core = data[:-1] if data.endswith(b"\n") else data.rstrip()
        if not core or not 48 <= core[-1] <= 57:
            raise ValueError("bad tail")
        _ctx.memo.clear()
        nums, _end = _scan((b"[" + core.translate(_TABLE) + b"]").decode())
        n, m, q = nums[0], nums[1], nums[2]
        if type(n) is not int or type(m) is not int or type(q) is not int:
            raise ValueError("bad header")
        if n < 1 or m < 0 or q < 0 or len(nums) != 3 + 3 * m + 2 * q:
            raise ValueError("bad length")
        return nums
    except Exception:
        return list(map(int, data.split()))


def solve(data):
    nums = _parse(data)
    n, m, q = nums[0], nums[1], nums[2]
    base = 3 + 3 * m
    qs = nums[base:base + 2 * q:2]
    ts = nums[base + 1:base + 2 * q:2]
    ans = [-1] * q

    if m == 0:
        for qi, (s, t) in enumerate(zip(qs, ts)):
            if s == t:
                ans[qi] = 0
        out = "\n".join(map(str, ans))
        if q:
            out += "\n"
        return out.encode()

    us = nums[3:base:3]
    vs = nums[4:base:3]
    ws = nums[5:base:3]
    maxw = max(ws)

    # Adjacency with edges packed as (w << 15) | v. A heap entry for a
    # distance d at node u is (d << 15) | u, so relaxing edge e from u is
    # one addition: ((d << 15) + e) is the packed entry for v. Self-loops
    # are kept: with non-negative weights they never improve a distance.
    adj = [[] for _ in range(n)]
    for u, v, w in zip(us, vs, ws):
        adj[u].append((w << 15) | v)

    # Group queries by source (array indexed by source id), each source
    # holding a dict from target to the query indices asking for it.
    # s == t answers 0 at once; unreachable targets keep the preset -1.
    src_groups = [None] * n
    src_list = []
    qi = 0
    for s, t in zip(qs, ts):
        if s == t:
            ans[qi] = 0
        else:
            g = src_groups[s]
            if g is None:
                src_groups[s] = {t: [qi]}
                src_list.append(s)
            else:
                lst = g.get(t)
                if lst is None:
                    g[t] = [qi]
                else:
                    lst.append(qi)
        qi += 1

    hp = heappush
    hpop = heappop
    # distpk[v] is the packed best entry (dist << 15) | v for the current
    # search; stamp[v] == cur marks it valid, so no clearing between
    # searches. A heap entry is stale exactly when it differs from
    # distpk[node].
    distpk = [INFPK] * n
    stamp = [0] * n
    cur = 0
    tmark = bytearray(n)
    # Small integer weights: Dial's bucket search beats the heap (bucket
    # pushes/pops are list appends/pops, no sift). Live distances always
    # lie within [curd, curd + maxw], so a circular bucket array wider
    # than maxw is exact. A scan guard falls back to the heap search if
    # distances run unexpectedly far.
    dial = maxw <= 128
    if dial:
        dist = [INF] * n
        bsize = 1 << maxw.bit_length()
        bmask = bsize - 1
        buckets = [[] for _ in range(bsize)]
    radj = None
    distpk_b = None
    stamp_b = None

    for s in src_list:
        need = src_groups[s]

        if dial:
            for t in need:
                tmark[t] = 1
            rem = len(need)
            cur += 1
            stamp[s] = cur
            dist[s] = 0
            buckets[0].append(s)
            used = [0]
            uapp = used.append
            live = 1
            curd = 0
            fell_back = False
            while live and rem:
                b = buckets[curd & bmask]
                while b:
                    u = b.pop()
                    live -= 1
                    if dist[u] != curd:
                        continue
                    if tmark[u]:
                        tmark[u] = 0
                        for qi2 in need.pop(u):
                            ans[qi2] = curd
                        rem -= 1
                        if rem == 0:
                            break
                    for e in adj[u]:
                        v = e & VMASK
                        nd = curd + (e >> 15)
                        if stamp[v] != cur:
                            stamp[v] = cur
                            dist[v] = nd
                            idx = nd & bmask
                            bb = buckets[idx]
                            if not bb:
                                uapp(idx)
                            bb.append(v)
                            live += 1
                        elif nd < dist[v]:
                            dist[v] = nd
                            idx = nd & bmask
                            bb = buckets[idx]
                            if not bb:
                                uapp(idx)
                            bb.append(v)
                            live += 1
                curd += 1
                if curd > 262144:
                    fell_back = True
                    break
            for idx in used:
                buckets[idx].clear()
            if fell_back and rem:
                # Heap finish for the targets Dial had not settled.
                cur += 1
                stamp[s] = cur
                distpk[s] = s
                heap = [s]
                while heap:
                    pk = hpop(heap)
                    u = pk & VMASK
                    if pk != distpk[u]:
                        continue
                    if tmark[u]:
                        tmark[u] = 0
                        d = pk >> 15
                        for qi2 in need.pop(u):
                            ans[qi2] = d
                        rem -= 1
                        if rem == 0:
                            break
                    dshift = pk - u
                    for e in adj[u]:
                        npk = dshift + e
                        v = npk & VMASK
                        if stamp[v] != cur:
                            stamp[v] = cur
                            distpk[v] = npk
                            hp(heap, npk)
                        elif npk < distpk[v]:
                            distpk[v] = npk
                            hp(heap, npk)
            for t in need:
                tmark[t] = 0
            continue

        if len(need) <= 2:
            # Few targets: bidirectional Dijkstra per target.
            if radj is None:
                radj = [[] for _ in range(n)]
                for u, au in enumerate(adj):
                    for e in au:
                        radj[e & VMASK].append((e & -32768) | u)
                distpk_b = [INFPK] * n
                stamp_b = [0] * n
            for t, lst in need.items():
                cur += 1
                stamp[s] = cur
                distpk[s] = s
                stamp_b[t] = cur
                distpk_b[t] = t
                hf = [s]
                hb = [t]
                mu = INF
                pops_f = 0
                pops_b = 0
                while hf and hb:
                    if (hf[0] >> 15) + (hb[0] >> 15) >= mu:
                        break
                    # The tests bound forward reach, not reverse reach: if
                    # the backward frontier is doing far more work than the
                    # forward one, stop expanding it and finish
                    # forward-only (the forward state and mu stay valid).
                    if pops_b > 256 and pops_b > 3 * pops_f + 128:
                        break
                    if hf[0] <= hb[0]:
                        pops_f += 1
                        pk = hpop(hf)
                        u = pk & VMASK
                        if pk != distpk[u]:
                            continue
                        if stamp_b[u] == cur:
                            cand = (pk >> 15) + (distpk_b[u] >> 15)
                            if cand < mu:
                                mu = cand
                        dshift = pk - u
                        for e in adj[u]:
                            npk = dshift + e
                            v = npk & VMASK
                            if stamp_b[v] == cur:
                                cand = (npk >> 15) + (distpk_b[v] >> 15)
                                if cand < mu:
                                    mu = cand
                            if stamp[v] != cur:
                                stamp[v] = cur
                                distpk[v] = npk
                                hp(hf, npk)
                            elif npk < distpk[v]:
                                distpk[v] = npk
                                hp(hf, npk)
                    else:
                        pops_b += 1
                        pk = hpop(hb)
                        u = pk & VMASK
                        if pk != distpk_b[u]:
                            continue
                        if stamp[u] == cur:
                            cand = (pk >> 15) + (distpk[u] >> 15)
                            if cand < mu:
                                mu = cand
                        dshift = pk - u
                        for e in radj[u]:
                            npk = dshift + e
                            v = npk & VMASK
                            if stamp[v] == cur:
                                cand = (npk >> 15) + (distpk[v] >> 15)
                                if cand < mu:
                                    mu = cand
                            if stamp_b[v] != cur:
                                stamp_b[v] = cur
                                distpk_b[v] = npk
                                hp(hb, npk)
                            elif npk < distpk_b[v]:
                                distpk_b[v] = npk
                                hp(hb, npk)
                # Forward-only finish (no-op when mu is already proven):
                # any s-t path through an unsettled forward node costs at
                # least the heap top, so stop once the top reaches mu.
                while hf and (hf[0] >> 15) < mu:
                    pk = hpop(hf)
                    u = pk & VMASK
                    if pk != distpk[u]:
                        continue
                    if u == t:
                        mu = pk >> 15
                        break
                    dshift = pk - u
                    for e in adj[u]:
                        npk = dshift + e
                        v = npk & VMASK
                        if stamp_b[v] == cur:
                            cand = (npk >> 15) + (distpk_b[v] >> 15)
                            if cand < mu:
                                mu = cand
                        if stamp[v] != cur:
                            stamp[v] = cur
                            distpk[v] = npk
                            hp(hf, npk)
                        elif npk < distpk[v]:
                            distpk[v] = npk
                            hp(hf, npk)
                if mu != INF:
                    for qi2 in lst:
                        ans[qi2] = mu
            continue

        # Many targets: one forward Dijkstra, stop when all targets settle.
        for t in need:
            tmark[t] = 1
        rem = len(need)
        cur += 1
        stamp[s] = cur
        distpk[s] = s
        heap = [s]
        while heap:
            pk = hpop(heap)
            u = pk & VMASK
            if pk != distpk[u]:
                continue
            if tmark[u]:
                tmark[u] = 0
                d = pk >> 15
                for qi2 in need.pop(u):
                    ans[qi2] = d
                rem -= 1
                if rem == 0:
                    break
            dshift = pk - u
            for e in adj[u]:
                npk = dshift + e
                v = npk & VMASK
                if stamp[v] != cur:
                    stamp[v] = cur
                    distpk[v] = npk
                    hp(heap, npk)
                elif npk < distpk[v]:
                    distpk[v] = npk
                    hp(heap, npk)
        for t in need:
            tmark[t] = 0

    out = "\n".join(map(str, ans))
    if q:
        out += "\n"
    return out.encode()


def main():
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as f:
        data = f.read()
    out = solve(data)
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    fd = os.open("/output/" + out_name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o666)
    view = memoryview(out)
    while view:
        view = view[os.write(fd, view):]
    os.close(fd)
    # Skip interpreter teardown (GC finalisation of the parse lists and
    # adjacency); the output is already flushed to the file.
    os._exit(0)


if __name__ == "__main__":
    main()
