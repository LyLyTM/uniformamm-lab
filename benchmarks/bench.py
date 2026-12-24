"""Benchmark tables for uniformamm-lab (exact Fraction arithmetic)."""
import math
import time
from fractions import Fraction as F
from itertools import combinations

from uniformammlab.core import (
    BUY, SELL, census_profiles, clearing, loo_certified,
    manipulation_audit, naive, order, pool_product_after, split,
    tick_mechanism, tol_certified,
)

RA, RB = F(10), F(20)
GRID = [F(1, 2), F(1), F(3, 2), F(2), F(5, 2), F(3), F(4)]


def audit_table(name, mech, profs):
    tot_v = tot = F(0)
    ir = wp = wq = feas = 0
    gain = F(0)
    for orders in profs:
        tot_v += clearing(orders, RA, RB)[1]
        P, alloc = mech(orders)
        tot += sum(alloc)
        feas += pool_product_after(alloc, orders, P, RA, RB) < RA * RB
        for u, gp, gq in manipulation_audit(mech, orders, RA, RB, GRID):
            ir += u < 0
            wp += gp > 0
            wq += gq > 0
            gain = max(gain, gp)
    n = len(profs)
    print(f"{name:22s} avgvol={float(tot/n):.3f} loss={float((tot_v-tot)/n):.3f} "
          f"IRviol={ir} WQICprice={wp} WQICqty={wq} maxgain={float(gain):.3f} "
          f"poolviol={feas}  (users={4*n})")


def main():
    t0 = time.time()
    profs = list(census_profiles(2, 2, [1, 2, 3], [1, 2]))
    print(f"== Table 1: census 2B+2S prices{{1,2,3}} qty{{1,2}} pool(10,20), "
          f"{len(profs)} profiles, avg V*="
          f"{float(sum(clearing(o, RA, RB)[1] for o in profs)/len(profs)):.3f}")
    audit_table("naive pro-rata", lambda o: naive(o, RA, RB), profs)
    audit_table("naive priority", lambda o: naive(o, RA, RB, priority=True), profs)
    audit_table("loo-certified", lambda o: loo_certified(o, RA, RB)[:2], profs)
    audit_table("tol-1/2 certified", lambda o: tol_certified(o, RA, RB, F(1, 2))[:2], profs)
    audit_table("tick-1/2 naive", lambda o: tick_mechanism(o, RA, RB, F(1, 2)), profs)
    audit_table("tick-1/2 certified",
                lambda o: tick_mechanism(o, RA, RB, F(1, 2), certified=True), profs)

    print("== Table 2: tick size vs certified volume (same census)")
    for delta in [F(1), F(1, 2), F(1, 4), F(1, 10)]:
        tot = sum(sum(tick_mechanism(o, RA, RB, delta, certified=True)[1])
                  for o in profs)
        print(f"tick={float(delta):.2f} certified avgvol={float(tot/len(profs)):.3f}")
    tot = sum(sum(loo_certified(o, RA, RB)[1]) for o in profs)
    print(f"exact-price certified avgvol={float(tot/len(profs)):.3f}")

    print("== Table 3: split-sample, census qty=1, all 16 seeds, per-seed audit")
    profs1 = list(census_profiles(2, 2, [1, 2, 3], [1]))
    for ext in (False, True):
        tot_v = tot = F(0)
        ir = wp = wq = checks = 0
        for orders in profs1:
            tot_v += clearing(orders, RA, RB)[1]
            for mask in range(16):
                mech = lambda o, m=mask: split(o, RA, RB, m, ext)
                tot += sum(mech(orders)[1]) / 16
                for u, gp, gq in manipulation_audit(mech, orders, RA, RB, GRID):
                    checks += 1
                    ir += u < 0
                    wp += gp > 0
                    wq += gq > 0
        print(f"ext={ext} expvol={float(tot/len(profs1)):.3f} "
              f"avgV*={float(tot_v/len(profs1)):.3f} IR={ir} "
              f"WQICprice={wp} WQICqty={wq} checks={checks}")

    print("== Table 4: split sample size k, census 3B+3S qty=1 (729 profiles)")
    profs6 = list(census_profiles(3, 3, [1, 2, 3], [1]))
    avg_v = sum(clearing(o, RA, RB)[1] for o in profs6) / len(profs6)
    for k in range(1, 6):
        masks = [sum(1 << i for i in c) for c in combinations(range(6), k)]
        row = []
        for ext in (False, True):
            tot = sum(sum(split(o, RA, RB, m, ext)[1])
                      for o in profs6 for m in masks) / (len(profs6) * len(masks))
            row.append(float(tot))
        print(f"k={k} expvol split={row[0]:.3f} split+cert={row[1]:.3f} "
              f"(avgV*={float(avg_v):.3f})")

    print("== Table 5: thickness family n buyers v=3, n-1 sellers c=1, "
          "1 marginal seller c=5/2, pool(1000,2000)")
    for n in (2, 3, 4, 6, 8, 12, 16, 24, 32):
        orders = tuple([order(BUY, 3, 1)] * n + [order(SELL, 1, 1)] * (n - 1)
                       + [order(SELL, F(5, 2), 1)])
        P, V = clearing(orders, 1000, 2000)
        _, ac, cert = loo_certified(orders, 1000, 2000)
        k = math.ceil(math.sqrt(2 * n))
        if math.comb(2 * n, k) <= 200000:
            masks = [sum(1 << i for i in c)
                     for c in combinations(range(2 * n), k)]
            ev = sum(sum(split(orders, 1000, 2000, m)[1])
                     for m in masks) / len(masks)
            evs = f"{float(ev):.2f}"
        else:
            evs = "  -  "
        print(f"n={n:2d} P={float(P):.4f} V*={V} certusers={len(cert)}/{2*n} "
              f"certvol={sum(ac)} splitk={k} expvol={evs}")

    print("== Table 6: whale buyer qty Q v=3 vs m sellers c=1, pool(100,200)")
    for Q, m in [(4, 4), (8, 8), (16, 16), (32, 32), (16, 4), (4, 16)]:
        orders = tuple([order(BUY, 3, Q)] + [order(SELL, 1, 1)] * m)
        P, V = clearing(orders, 100, 200)
        _, ac, cert = loo_certified(orders, 100, 200)
        print(f"Q={Q:2d} m={m:2d} P={float(P):.4f} V*={V} "
              f"certusers={len(cert)}/{m+1} certvol={sum(ac)}")

    print("== Table 7: pool depth (spot=2), census Table 1 profiles")
    for Ra in (2, 5, 10, 50, 1000):
        Rb = 2 * Ra
        tot_v = tot_c = F(0)
        cert_users = 0
        for orders in profs:
            tot_v += clearing(orders, Ra, Rb)[1]
            _, ac, cert = loo_certified(orders, Ra, Rb)
            tot_c += sum(ac)
            cert_users += len(cert)
        print(f"Ra={Ra:5d} avgV*={float(tot_v/len(profs)):.3f} "
              f"certvol={float(tot_c/len(profs)):.3f} "
              f"certusers={cert_users}/{4*len(profs)}")

    print(f"total {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
