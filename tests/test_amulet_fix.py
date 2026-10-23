"""Regression tests using installed DST Lua 5.1 components; no game/save writes.

Usage: python tests/test_amulet_fix.py --game-dir PATH [--mod-dir PATH]
The default mod directory is this test file's parent project directory.
Original game scripts are read directly from scripts.zip and never copied.
"""

from pathlib import Path
import argparse
import math
import re
import sys
import unittest
import zipfile

from lupa.lua51 import LuaRuntime

GAME_SCRIPTS = None

# Exact defective finiteuses behavior from workshop 3728510148; kept as a
# regression fixture so testing a patched project still reproduces the bug.
OLD_MOD = """
AddPrefabPostInit("amulet", function(inst)
    if not GLOBAL.TheWorld.ismastersim then return end
    inst.components.finiteuses:SetMaxUses(math.huge)
    inst.components.finiteuses:SetUses(math.huge)
    inst.components.finiteuses.Use = function() end
end)
"""

HARNESS = """
GLOBAL = _G
TheWorld = {ismastersim = true}
local postinits = {}
function AddPrefabPostInit(name, fn) postinits[name] = fn end

function make_item(name, total)
    local inst = {prefab = name, components = {}, tags = {}, events = {}}
    function inst:PushEvent(name, data)
        self.events[#self.events + 1] = {name = name, data = data}
    end
    function inst:AddTag(name) self.tags[name] = true end
    function inst:RemoveTag(name) self.tags[name] = nil end
    local finiteuses = FiniteUses(inst)
    inst.components.finiteuses = finiteuses
    finiteuses:SetMaxUses(total)
    finiteuses:SetUses(total)
    if postinits[name] then postinits[name](inst) end
    return inst
end

function run_ruins_trap(item)
    local original_random = math.random
    local count = 0
    math.random = function()
        count = count + 1
        -- First roll selects finiteuses; second applies -10% durability.
        return count == 1 and 0.1 or 0.25
    end
    GetRandomItem = function(items) return items[1] end
    local inventory = {}
    function inventory:FindItems(predicate)
        assert(predicate(item), "The trap must target the real finiteuses item")
        return {item}
    end
    local ok, err = pcall(ChestOpenFunctions.inventory, nil, nil,
        {doer = {components = {inventory = inventory}}})
    math.random = original_random
    assert(ok, err)
end

function dump_component(component)
    return DataDumper(component:OnSave(), nil, true)
end

function parse_finite_save(source)
    local fn = loadstring(source)
    if not fn then return false end
    local ok, value = pcall(fn)
    if not ok or type(value) ~= "table" then return false end
    local uses = value.uses
    return type(uses) == "number" and uses == uses
        and uses ~= math.huge and uses ~= -math.huge
end
"""


def new_runtime(mod_source):
    lua = LuaRuntime(unpack_returned_tuples=True)
    with zipfile.ZipFile(GAME_SCRIPTS) as archive:
        read = lambda path: archive.read("scripts/" + path).decode("utf-8-sig")
        lua.execute(read("class.lua"))
        lua.globals().FiniteUses = lua.execute(read("components/finiteuses.lua"))
        lua.execute(read("dumper.lua"))
        lua.globals().ChestOpenFunctions = lua.execute(read("scenarios/chest_openfunctions.lua"))
        util = read("util.lua")
        variance = re.search(
            r"function GetRandomWithVariance\(baseval, randomval\).*?\nend", util, re.S
        )
        if not variance:
            raise AssertionError("Cannot find the game's GetRandomWithVariance implementation")
        lua.execute(variance.group(0))
    lua.execute(HARNESS)
    lua.execute(mod_source)
    return lua


def component(item):
    return item.components.finiteuses


class AmuletFixRegression(unittest.TestCase):
    mod_source = None

    def setUp(self):
        self.lua = new_runtime(self.mod_source)

    def test_original_mod_reproduces_ruins_trap_save_corruption(self):
        lua = new_runtime(OLD_MOD)
        item = lua.globals().make_item("amulet", 20)
        finiteuses = component(item)
        self.assertTrue(math.isinf(finiteuses.total))
        self.assertTrue(math.isnan(finiteuses.GetPercent(finiteuses)))
        # Initially inf == inf, so OnSave omits the component. The trap is
        # what writes NaN into current and makes it enter the saved data.
        self.assertIsNone(finiteuses.OnSave(finiteuses))
        lua.globals().run_ruins_trap(item)
        self.assertTrue(math.isnan(finiteuses.current))
        self.assertTrue(math.isnan(finiteuses.OnSave(finiteuses).uses))
        serialized = lua.globals().dump_component(finiteuses)
        self.assertFalse(lua.globals().parse_finite_save(serialized))
        print("\nReproduced old serialized component:", serialized)

    def test_observed_windows_nan_token_is_invalid_lua(self):
        self.assertTrue(self.lua.eval("loadstring('return {uses=-1.#IND}') == nil"))

    def test_finite_total_and_no_consumption_for_all_finiteuse_amulets(self):
        for name, total in (("amulet", 20), ("greenamulet", 5), ("orangeamulet", 225)):
            with self.subTest(prefab=name):
                item = self.lua.globals().make_item(name, total)
                finiteuses = component(item)
                self.assertEqual(finiteuses.total, total)
                self.assertEqual(finiteuses.GetPercent(finiteuses), 1)
                for amount in (None, 1, 10000):
                    finiteuses.Use(finiteuses, amount)
                self.assertEqual(finiteuses.current, total)
                self.assertIsNone(finiteuses.OnSave(finiteuses))

    def test_original_ruins_trap_saves_a_finite_parseable_value_after_fix(self):
        item = self.lua.globals().make_item("amulet", 20)
        self.lua.globals().run_ruins_trap(item)
        finiteuses = component(item)
        self.assertAlmostEqual(finiteuses.current, 18)
        self.assertAlmostEqual(finiteuses.GetPercent(finiteuses), 0.9)
        self.assertTrue(self.lua.globals().parse_finite_save(
            self.lua.globals().dump_component(finiteuses)))

    def test_nonfinite_values_are_repaired_before_original_setuses_and_onload(self):
        item = self.lua.globals().make_item("amulet", 20)
        finiteuses = component(item)
        for value in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(value=str(value)):
                finiteuses.SetUses(finiteuses, value)
                self.assertEqual(finiteuses.current, 20)
                self.assertEqual(finiteuses.GetPercent(finiteuses), 1)
                finiteuses.OnLoad(finiteuses, self.lua.table_from({"uses": value}))
                self.assertEqual(finiteuses.current, 20)
                self.assertIsNone(finiteuses.OnSave(finiteuses))

    def test_original_save_load_roundtrip_and_percent_updates_are_preserved(self):
        item = self.lua.globals().make_item("amulet", 20)
        finiteuses = component(item)
        self.lua.globals().tested_component = finiteuses
        self.assertTrue(self.lua.eval("tested_component.OnSave == FiniteUses.OnSave"))
        self.assertTrue(self.lua.eval("tested_component.OnLoad == FiniteUses.OnLoad"))
        for percent in (0.1, 0.37, 0.75, 0.99):
            with self.subTest(percent=percent):
                finiteuses.SetPercent(finiteuses, percent)
                source = self.lua.globals().dump_component(finiteuses)
                self.assertTrue(self.lua.globals().parse_finite_save(source))
                loaded = self.lua.execute(source)
                restored = component(self.lua.globals().make_item("amulet", 20))
                restored.OnLoad(restored, loaded)
                self.assertAlmostEqual(restored.current, 20 * percent)
                self.assertAlmostEqual(restored.GetPercent(restored), percent)
                # A legitimate finite value still reaches the original method.
                last_event = restored.inst.events[len(restored.inst.events)]
                self.assertEqual(last_event.name, "percentusedchange")
                self.assertAlmostEqual(last_event.data.percent, percent)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", type=Path, required=True,
                        help="Local Don't Starve Together installation directory")
    parser.add_argument("--mod-dir", type=Path,
                        default=Path(__file__).resolve().parent.parent,
                        help="Mod project directory; defaults to this test's parent project")
    args = parser.parse_args()
    GAME_SCRIPTS = args.game_dir / "data" / "databundles" / "scripts.zip"
    if not GAME_SCRIPTS.is_file():
        parser.error("--game-dir must contain data/databundles/scripts.zip")
    modmain = args.mod_dir / "modmain.lua"
    if not modmain.is_file():
        parser.error("--mod-dir must contain modmain.lua")
    AmuletFixRegression.mod_source = modmain.read_text(encoding="utf-8-sig")
    print("Testing project:", args.mod_dir.resolve(), flush=True)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
