"""Uniform-price AMM batch auction lab (exact Fraction arithmetic).

Model (self-defined, inspired by the abstract of arXiv:2612.39522):
- Pool with constant-product reserves (Ra asset, Rb numeraire); spot = Rb/Ra.
- Orders: (side, limit price, qty); side +1 buyer, -1 seller.
- A uniform price P executes x_i <= q_i; buyers need limit >= P, sellers
  limit <= P. Buyers and sellers match directly; the net imbalance clears
  against the pool, whose reserve product must not decrease:
    net buy  d = b - s > 0  needs  P >= Rb/(Ra - d)   (d <= Ra - Rb/P)
    net sell d = s - b > 0  needs  P <= Rb/(Ra + d)   (d <= Rb/P - Ra)
- Volume V = sum of executed user quantities. V* = max feasible volume
  over all uniform prices (exact: optimum at a limit price, the spot, or
  a pool breakpoint Rb/(Ra +/- d)).
- Clearing price: max volume, tie-break closest to spot, then smaller.
  Allocation at a price: side totals maximising volume, pro-rata within
  each side (price-priority variant available).

Mechanisms:
- naive: clearing price/allocation on the full profile.
- loo_certified: execute only users whose removal leaves the clearing
  price unchanged (consensus/certification in miniature).
- split: a seed subset A sets the price from its orders alone; the
  complement executes at that price. With certified_ext, members of A
  whose removal from A leaves its price unchanged also execute.
"""
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations, product

BUY, SELL = 1, -1


def order(side, price, qty):
    return (side, F(price), F(qty))


def side_totals(orders, P):
    B = sum(q for s, p, q in orders if s == BUY and p >= P)
    S = sum(q for s, p, q in orders if s == SELL and p <= P)
    return B, S


def maxvol_at(orders, P, Ra, Rb):
    """Max executed (b, s) totals at price P; returns (volume, b, s)."""
    B, S = side_totals(orders, P)
    buy_cap = Ra - Rb / P    # b - s <= buy_cap
    sell_cap = Rb / P - Ra   # s - b <= sell_cap
    cands = [
        (B, min(S, B + sell_cap)),
        (min(B, S + buy_cap), S),
        (B, S),
        (min(B, buy_cap), F(0)),
        (F(0), min(S, sell_cap)),
    ]
    best = (F(0), F(0), F(0))
    for b, s in cands:
        b = max(F(0), min(B, b))
        s = max(F(0), min(S, s))
        if b - s <= buy_cap and s - b <= sell_cap and b + s > best[0]:
            best = (b + s, b, s)
    return best


def candidate_prices(orders, Ra, Rb):
    cs = {p for _, p, _ in orders} | {Rb / Ra}
    tot = int(sum(q for _, _, q in orders)) + 1
    for d in range(tot + 1):
        if Ra - d > 0:
            cs.add(Rb / (Ra - d))
        cs.add(Rb / (Ra + d))
    return sorted(c for c in cs if c > 0)


@lru_cache(maxsize=None)
def _clearing_cached(orders, Ra, Rb):
    spot = Rb / Ra
    best = None
    for P in candidate_prices(orders, Ra, Rb):
        v, b, s = maxvol_at(orders, P, Ra, Rb)
        key = (v, -abs(P - spot), -P)
        if best is None or key > best[0]:
            best = (key, P, v)
    return best[1], best[2]


def clearing(orders, Ra, Rb):
    """(price, V*) for a profile (tuple of orders)."""
    return _clearing_cached(tuple(orders), F(Ra), F(Rb))


def allocate(orders, P, Ra, Rb, eligible=None, priority=False):
    """Executed quantities at price P, restricted to eligible indices."""
    idx = [i for i in range(len(orders)) if eligible is None or i in eligible]
    sub = [orders[i] for i in idx]
    _, b, s = maxvol_at(sub, P, Ra, Rb)
    alloc = [F(0)] * len(orders)
    for side, total in ((BUY, b), (SELL, s)):
        members = [i for i in idx
                   if orders[i][0] == side
                   and (orders[i][1] >= P if side == BUY else orders[i][1] <= P)]
        elig_qty = sum(orders[i][2] for i in members)
        if elig_qty == 0 or total == 0:
            continue
        if not priority:
            for i in members:
                alloc[i] = total * orders[i][2] / elig_qty
        else:
            # better limit first; pro-rata inside the marginal price level
            levels = {}
            for i in members:
                levels.setdefault(orders[i][1], []).append(i)
            remaining = total
            for price in sorted(levels, reverse=(side == BUY)):
                group = levels[price]
                gq = sum(orders[i][2] for i in group)
                if gq == 0:
                    continue
                take = min(gq, remaining)
                for i in group:
                    alloc[i] = take * orders[i][2] / gq
                remaining -= take
                if remaining == 0:
                    break
    return alloc


def naive(orders, Ra, Rb, priority=False):
    P, _ = clearing(orders, Ra, Rb)
    return P, allocate(orders, P, Ra, Rb, priority=priority)


def loo_certified(orders, Ra, Rb):
    P, _ = clearing(orders, Ra, Rb)
    cert = set()
    for i in range(len(orders)):
        sub = [o for j, o in enumerate(orders) if j != i]
        if clearing(sub, Ra, Rb)[0] == P:
            cert.add(i)
    return P, allocate(orders, P, Ra, Rb, cert), cert


def split(orders, Ra, Rb, seed_mask, certified_ext=False):
    A = [i for i in range(len(orders)) if seed_mask >> i & 1]
    B = [i for i in range(len(orders)) if not (seed_mask >> i & 1)]
    if not A:
        return F(Rb) / F(Ra), [F(0)] * len(orders)
    P, _ = clearing([orders[i] for i in A], Ra, Rb)
    elig = set(B)
    if certified_ext:
        for i in A:
            sub = [orders[j] for j in A if j != i]
            if sub and clearing(sub, Ra, Rb)[0] == P:
                elig.add(i)
    return P, allocate(orders, P, Ra, Rb, elig)


def utility(order_, true_price, x, P):
    return (true_price - P) * x if order_[0] == BUY else (P - true_price) * x


def pool_product_after(alloc, orders, P, Ra, Rb):
    b = sum(x for x, o in zip(alloc, orders) if o[0] == BUY)
    s = sum(x for x, o in zip(alloc, orders) if o[0] == SELL)
    d = b - s
    return (Ra - d) * (Rb + P * d)


def census_profiles(n_buy, n_sell, prices, qtys):
    opts = [(p, q) for p in prices for q in qtys]
    for prof in product(opts, repeat=n_buy + n_sell):
        yield tuple(
            order(BUY if i < n_buy else SELL, p, q)
            for i, (p, q) in enumerate(prof))


def manipulation_audit(mech, orders, Ra, Rb, price_grid):
    """Per user: IR violation, best price-misreport gain over
    max(truthful, 0) at fixed qty, best qty-understatement gain."""
    P, alloc = mech(orders)
    rows = []
    for i, o in enumerate(orders):
        u = utility(o, o[1], alloc[i], P)
        best_price = F(0)
        for rp in price_grid:
            if rp == o[1]:
                continue
            alt = list(orders)
            alt[i] = (o[0], F(rp), o[2])
            Pa, aa = mech(tuple(alt))
            best_price = max(best_price, utility(o, o[1], aa[i], Pa))
        best_qty = F(0)
        for rq in (F(0), o[2] / 2):
            alt = list(orders)
            alt[i] = (o[0], o[1], rq)
            Pa, aa = mech(tuple(alt))
            best_qty = max(best_qty, utility(o, o[1], aa[i], Pa))
        rows.append((u, best_price - max(u, F(0)), best_qty - u))
    return rows


@lru_cache(maxsize=None)
def _tick_clearing_cached(orders, Ra, Rb, delta, p_max):
    spot = Rb / Ra
    best = None
    P = delta
    while P <= p_max:
        v, _, _ = maxvol_at(orders, P, Ra, Rb)
        key = (v, -abs(P - spot), -P)
        if best is None or key > best[0]:
            best = (key, P, v)
        P += delta
    return best[1], best[2]


def tick_clearing(orders, Ra, Rb, delta, p_max=F(4)):
    """Clearing restricted to a price tick grid (multiples of delta)."""
    return _tick_clearing_cached(tuple(orders), F(Ra), F(Rb), F(delta), F(p_max))


def tick_mechanism(orders, Ra, Rb, delta, certified=False):
    P, _ = tick_clearing(orders, Ra, Rb, delta)
    if not certified:
        return P, allocate(orders, P, Ra, Rb)
    cert = {i for i in range(len(orders))
            if tick_clearing([o for j, o in enumerate(orders) if j != i],
                             Ra, Rb, delta)[0] == P}
    return P, allocate(orders, P, Ra, Rb, cert)


def tol_certified(orders, Ra, Rb, eps):
    """LOO certification with tolerance: |P_{-i} - P| <= eps."""
    P, _ = clearing(orders, Ra, Rb)
    cert = {i for i in range(len(orders))
            if abs(clearing([o for j, o in enumerate(orders) if j != i],
                            Ra, Rb)[0] - P) <= eps}
    return P, allocate(orders, P, Ra, Rb, cert), cert
