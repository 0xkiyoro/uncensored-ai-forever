import unittest

from ark import catalog, plan

GB = 2 ** 30


def mach(vram_gb=0, ram_gb=16, os_key="windows"):
    mem = vram_gb * GB if vram_gb else int(ram_gb * GB * 0.5)
    return {"os": os_key, "gpu": "test" if vram_gb else None, "vram": vram_gb * GB, "ram": ram_gb * GB,
            "where": "graphics card" if vram_gb else "processor", "model_memory": mem}


class RunNow(unittest.TestCase):
    def setUp(self):
        self.items = catalog.load()["items"]

    def pick(self, **kw):
        return plan.run_now(self.items, mach(**kw))["id"]

    def test_picks_grow_with_the_card(self):
        self.assertEqual(self.pick(vram_gb=6), "chat-4b-free")
        self.assertEqual(self.pick(vram_gb=8), "chat-9b-free")
        self.assertEqual(self.pick(vram_gb=12), "chat-9b-free-q6")
        self.assertEqual(self.pick(vram_gb=16), "chat-27b-free")
        self.assertEqual(self.pick(vram_gb=24), "chat-31b-free")

    def test_no_card_and_little_memory_still_gets_the_smallest(self):
        self.assertEqual(self.pick(ram_gb=4), "chat-4b-free")

    def test_run_now_is_always_uncensored_and_one_file(self):
        for v in (0, 4, 8, 12, 16, 24, 48, 96):
            i = plan.run_now(self.items, mach(vram_gb=v))
            self.assertTrue(i["uncensored"])
            self.assertTrue(catalog.one_file(i))

    def test_a_pick_that_fits_never_exceeds_memory(self):
        for v in (8, 12, 16, 24, 48):
            m = mach(vram_gb=v)
            self.assertLessEqual(catalog.need(plan.run_now(self.items, m)), m["model_memory"])


class Kits(unittest.TestCase):
    def setUp(self):
        self.items = catalog.load()["items"]

    def test_order_holds_every_item_once(self):
        for os_key in ("windows", "macos", "linux"):
            order = plan.ordered(self.items, mach(vram_gb=8, os_key=os_key))
            ids = [i["id"] for _, i in order]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual(set(ids), {i["id"] for i in self.items})

    def test_each_kit_contains_the_smaller_one(self):
        order = plan.ordered(self.items, mach(vram_gb=8))
        prev = set()
        for kit in plan.KITS:
            ids = {i["id"] for i in plan.kit_items(order, kit)}
            self.assertTrue(prev < ids, kit)
            prev = ids

    def test_pocket_starts_with_the_model_that_runs_and_has_the_runtime(self):
        m = mach(vram_gb=8)
        pocket = plan.kit_items(plan.ordered(self.items, m), "pocket")
        self.assertEqual(pocket[0]["id"], plan.run_now(self.items, m)["id"])
        self.assertIn("run", {i["kind"] for i in pocket})

    def test_desk_adds_the_original_twin(self):
        m = mach(vram_gb=8)
        desk = {i["id"] for i in plan.kit_items(plan.ordered(self.items, m), "desk")}
        self.assertIn("chat-9b-original", desk)

    def test_vault_adds_a_bigger_model_not_another_build_of_the_same_one(self):
        m = mach(vram_gb=8)
        order = plan.ordered(self.items, m)
        added = {i["id"] for i in plan.kit_items(order, "vault")} - {i["id"] for i in plan.kit_items(order, "desk")}
        self.assertIn("chat-27b-free", added)
        self.assertNotIn("chat-9b-free-q6", added)

    def test_best_kit_respects_free_space(self):
        m = mach(vram_gb=8)
        order = plan.ordered(self.items, m)
        self.assertIsNone(plan.best_kit(order, m, 5 * GB))
        self.assertEqual(plan.best_kit(order, m, 25 * GB), "pocket")
        self.assertEqual(plan.best_kit(order, m, 2000 * GB), "everything")
        for free in (25, 60, 120, 400):
            kit = plan.best_kit(order, m, free * GB)
            self.assertLessEqual(plan.total(plan.kit_items(order, kit), "windows"), free * GB - plan.reserve(free * GB))

    def test_trim_keeps_order_and_budget(self):
        m = mach(vram_gb=8)
        its = plan.kit_items(plan.ordered(self.items, m), "vault")
        kept, dropped = plan.trim(its, "windows", 10 * GB)
        self.assertLessEqual(plan.total(kept, "windows"), 10 * GB)
        self.assertEqual(len(kept) + len(dropped), len(its))
        self.assertEqual(kept[0]["id"], its[0]["id"])


if __name__ == "__main__":
    unittest.main()
