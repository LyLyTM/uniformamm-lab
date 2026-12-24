import unittest
from fractions import Fraction as F
from itertools import product

from uniformammlab.core import (
    BUY, SELL, allocate, census_profiles, clearing, loo_certified,
    manipulation_audit, maxvol_at, naive, order, pool_product_after,
    split, utility,
)

RA, RB = F(10), F(20)
GRID = [F(1, 2), F(3, 2), F(5, 2), F(4)]


class TestMaxvol(unittest.TestCase):
    def test_matches_brute_grid(self):
        orders = (order(BUY, 3, 2), order(BUY, 2, 1),
                  order(SELL, 1, 2), order(SELL, 2, 1))
        for P in [F(1), F(3, 2), F(2), F(5, 2), F(3)]:
            v, b, s = maxvol_at(orders, P, RA, RB)
            brute = F(0)
            for bb in [F(i, 4) for i in range(13)]:
                for ss in [F(i, 4) for i in range(13)]:
                    B = sum(q for sd, p, q in orders if sd == BUY and p >= P)
                    S = sum(q for sd, p, q in orders if sd == SELL and p <= P)
                    if bb <= B and ss <= S and bb - ss <= RA - RB / P \
                            and ss - bb <= RB / P - RA:
                        brute = max(brute, bb + ss)
            self.assertEqual(v, brute)
            self.assertEqual(v, b + s)

    def test_pool_product_never_decreases(self):
        for orders in census_profiles(2, 2, [1, 2, 3], [1, 2]):
            for P, alloc in (naive(orders, RA, RB),
                             loo_certified(orders, RA, RB)[:2]):
                self.assertGreaterEqual(
                    pool_product_after(alloc, orders, P, RA, RB), RA * RB)
                for x, o in zip(alloc, orders):
                    self.assertLessEqual(x, o[2])
                    if x > 0:
                        self.assertTrue(o[1] >= P if o[0] == BUY else o[1] <= P)

    def test_clearing_is_volume_optimal(self):
        for orders in census_profiles(2, 2, [1, 2, 3], [1]):
            P, V = clearing(orders, RA, RB)
            for num in range(1, 41):
                v, _, _ = maxvol_at(orders, F(num, 10), RA, RB)
                self.assertLessEqual(v, V)
            self.assertEqual(maxvol_at(orders, P, RA, RB)[0], V)


class TestMechanisms(unittest.TestCase):
    def test_naive_ir_and_volume(self):
        for orders in census_profiles(2, 2, [1, 2, 3], [1, 2]):
            P, alloc = naive(orders, RA, RB)
            _, V = clearing(orders, RA, RB)
            self.assertEqual(sum(alloc), V)
            for x, o in zip(alloc, orders):
                self.assertGreaterEqual(utility(o, o[1], x, P), 0)

    def test_split_wqic_exact_census(self):
        # Price comes from the seed subset A; executed users are outside A
        # (utility of A members is identically 0), so no price misreport
        # or quantity understatement can help, for every seed.
        for orders in census_profiles(2, 2, [1, 2, 3], [1]):
            for mask in range(16):
                mech = lambda o, m=mask: split(o, RA, RB, m)
                for u, gp, gq in manipulation_audit(mech, orders, RA, RB, GRID):
                    self.assertGreaterEqual(u, 0)
                    self.assertLessEqual(gp, 0)
                    self.assertLessEqual(gq, 0)

    def test_certified_is_subset_and_loses_volume(self):
        orders = (order(BUY, 3, 2), order(BUY, 2, 1),
                  order(SELL, 1, 2), order(SELL, 2, 1))
        P, alloc, cert = loo_certified(orders, RA, RB)
        self.assertEqual(cert, {1, 3})
        self.assertLess(sum(alloc), clearing(orders, RA, RB)[1])

    def test_whale_breakpoint_kills_certification(self):
        # Price pinned at a pool breakpoint moves when any seller leaves,
        # so exact-equality certification certifies nobody.
        orders = tuple([order(BUY, 3, 8)] + [order(SELL, 1, 1)] * 8)
        P, alloc, cert = loo_certified(orders, F(100), F(200))
        self.assertEqual(cert, set())
        self.assertEqual(sum(alloc), 0)
        self.assertEqual(clearing(orders, F(100), F(200))[1], 16)

    def test_priority_allocation_respects_limits(self):
        orders = (order(BUY, 3, 2), order(BUY, 2, 2),
                  order(SELL, 1, 1), order(SELL, 2, 1))
        P, alloc = naive(orders, RA, RB, priority=True)
        self.assertEqual(sum(alloc), clearing(orders, RA, RB)[1])
        self.assertGreaterEqual(alloc[0], alloc[1])


if __name__ == "__main__":
    unittest.main()
