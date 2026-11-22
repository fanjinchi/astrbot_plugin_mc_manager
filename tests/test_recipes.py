"""配方知识库的离线回归：扫描/抽取/条件/tag/死配方/查询/降级。

标准库 unittest，临时目录 + 构造 jar 隔离；这些用例是派生缓存的离线证据，不替代真实服务器验证。
"""

import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kb import query as kb_query  # noqa: E402
from kb import recipe_query, recipes, store  # noqa: E402


def _mods_toml(mod_id):
    return 'modLoader="javafml"\n[[mods]]\nmodId="%s"\ndisplayName="%s"\n' % (
        mod_id,
        mod_id,
    )


def _jar(path, files):
    with zipfile.ZipFile(path, "w") as zf:
        for name, payload in files.items():
            if isinstance(payload, (dict, list)):
                payload = json.dumps(payload, ensure_ascii=False)
            zf.writestr(name, payload)


def _make_server(root):
    mods = os.path.join(root, "mods")
    os.makedirs(mods)
    _jar(
        os.path.join(mods, "testmod.jar"),
        {
            "META-INF/mods.toml": _mods_toml("testmod"),
            "data/testmod/recipes/shaped.json": {
                "type": "minecraft:crafting_shaped",
                "pattern": ["III", "III", "III"],
                "key": {"I": {"item": "minecraft:iron_ingot"}},
                "result": {"item": "minecraft:iron_block"},
            },
            "data/testmod/recipes/smelting.json": {
                "type": "minecraft:smelting",
                "ingredient": {"item": "minecraft:iron_ore"},
                "result": "minecraft:iron_ingot",
                "cookingtime": 200,
                "experience": 0.7,
            },
            "data/testmod/recipes/conditional.json": {
                "type": "forge:conditional",
                "recipes": [
                    {
                        "conditions": [{"type": "forge:false"}],
                        "recipe": {
                            "type": "minecraft:crafting_shapeless",
                            "ingredients": [{"item": "this_item:does_not_exist"}],
                            "result": {"item": "this_item:does_not_exist"},
                        },
                    },
                    {
                        "conditions": [
                            {"type": "forge:mod_loaded", "modid": "testmod"}
                        ],
                        "recipe": {
                            "type": "minecraft:crafting_shapeless",
                            "ingredients": [{"item": "minecraft:iron_ingot"}],
                            "result": {"item": "testmod:thing"},
                        },
                    },
                ],
            },
            "data/testmod/recipes/unknown_cond.json": {
                "type": "minecraft:crafting_shapeless",
                "conditions": [{"type": "testmod:config"}],
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "testmod:thing"},
            },
            "data/testmod/recipes/tagged.json": {
                "type": "testmod:tagged",
                "ingredients": [{"tag": "testmod:ingots"}],
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/unknown.json": {
                "type": "testmod:weird",
                "input": {"item": "testmod:thing"},
            },
            "data/testmod/recipes/salvaging.json": {
                "type": "apotheosis:salvaging",
                "input": {"item": "testmod:gear"},
                "outputs": [
                    {"min_count": 1, "max_count": 3, "stack": {"item": "testmod:ingot"}}
                ],
            },
            "data/testmod/recipes/meadow_cond.json": {
                "type": "meadow:conditional",
                "conditions": [{"type": "forge:mod_loaded", "modid": "testmod"}],
                "recipe": {
                    "type": "meadow:woodcutting",
                    "inputItem": {"tag": "testmod:ingots"},
                    "outputItem": "testmod:gear",
                    "outputAmount": 2,
                },
            },
            "data/testmod/recipes/stonecut_dict.json": {
                "type": "minecraft:stonecutting",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"id": "testmod:gear", "count": 2},
            },
            "data/testmod/recipes/dup_output.json": {
                "type": "create:crushing",
                "ingredients": [{"item": "minecraft:iron_ore"}],
                "results": [
                    {"item": "testmod:gear"},
                    {"item": "testmod:gear", "chance": 0.5},
                ],
            },
            "data/testmod/recipes/tag_output.json": {
                "type": "testmod:casting",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"tag": "testmod:ingots"},
            },
            "data/testmod/recipes/bf_shaped.json": {
                "type": "bf_blockpack:crafting_shaped",
                "pattern": ["II"],
                "key": {"I": {"item": "minecraft:iron_ingot"}},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/seq.json": {
                "type": "create:sequenced_assembly",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "loops": 3,
                "transitionalItem": {"item": "testmod:thing"},
                "sequence": [
                    {
                        "ingredients": [
                            {"item": "testmod:thing"},
                            {"item": "minecraft:gold_ingot"},
                        ]
                    }
                ],
                "results": [{"item": "testmod:gear", "chance": 8.0}],
            },
            "data/testmod/recipes/bad.json": {
                "type": "testmod:weird",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "testmod:gear", "chance": "50%"},
            },
            "data/testmod/recipes/byproducts.json": {
                "type": "testmod:smelt",
                "ingredients": [{"item": "minecraft:iron_ore"}],
                "result": {"item": "testmod:gear"},
                "byproducts": [{"item": "testmod:ingot"}],
            },
            "data/testmod/recipes/enchanted.json": {
                "type": "createaddition:charging",
                "input": {"item": "minecraft:book"},
                "result": {
                    "item": "minecraft:enchanted_book",
                    "count": 1,
                    "nbt": {
                        "StoredEnchantments": [
                            {"id": "minecraft:channeling", "lvl": 1}
                        ]
                    },
                },
            },
            "data/testmod/recipes/nbt_only.json": {
                "type": "touhou_little_maid:altar_crafting",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "output": {"nbt": {"Item": {"id": "testmod:gear"}}},
            },
            "data/testmod/recipes/array_input.json": {
                "type": "testmod:craft",
                "ingredients": [
                    [{"item": "minecraft:iron_ingot"}, {"item": "minecraft:gold_ingot"}]
                ],
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/list_ingredient.json": {
                "type": "minecraft:smelting",
                "ingredient": [
                    {"item": "minecraft:iron_ore"},
                    {"item": "minecraft:gold_ore"},
                ],
                "result": "minecraft:iron_ingot",
            },
            "data/testmod/recipes/list_input.json": {
                "type": "botania:mana_infusion",
                "input": [
                    {"item": "minecraft:iron_ingot"},
                    {"item": "minecraft:gold_ingot"},
                ],
                "output": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/list_pattern_item.json": {
                "type": "tconstruct:part_builder",
                "pattern": "testmod:gear",
                "pattern_item": [
                    {"tag": "testmod:ingots"},
                    {"item": "testmod:gear"},
                ],
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/list_cast.json": {
                "type": "tconstruct:casting_basin",
                "cast": [
                    {"item": "minecraft:iron_ingot"},
                    {"item": "minecraft:gold_ingot"},
                ],
                "fluid": {"amount": 500, "tag": "testmod:molten"},
                "result": "testmod:gear",
            },
            "data/testmod/recipes/nested_ingredient.json": {
                "type": "ad_astra:nasa_workbench",
                "ingredients": [
                    {"ingredient": {"item": "testmod:gear"}},
                    {"ingredient": {"tag": "testmod:ingots"}},
                ],
                "result": {"item": "testmod:thing"},
            },
            "data/testmod/recipes/nested_inputs.json": {
                "type": "tconstruct:swappable_modifier",
                "inputs": [
                    {"ingredient": [{"item": "testmod:gear"}]},
                    {"tag": "testmod:ingots"},
                ],
                "result": {"item": "testmod:thing"},
            },
            "data/testmod/recipes/pattern_plus_ingredients.json": {
                "type": "ars_nouveau:book_upgrade",
                "pattern": ["   ", " y ", "   "],
                "key": {"y": {"item": "testmod:thing"}},
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/uncrafting.json": {
                "type": "twilightforest:uncrafting",
                "cost": 4,
                "count": 8,
                "ingredient": {"item": "testmod:gear"},
                "key": {"A": {"item": "minecraft:iron_ingot"}},
                "pattern": ["AAA", "A A", "AAA"],
            },
            "data/testmod/recipes/overridden.json": {
                "type": "minecraft:crafting_shaped",
                "pattern": ["II"],
                "key": {"I": {"item": "minecraft:iron_ingot"}},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/emptied.json": {
                "type": "minecraft:crafting_shapeless",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/multi.json": {
                "type": "forge:conditional",
                "recipes": [
                    {
                        "conditions": [{"type": "forge:mod_loaded", "modid": "testmod"}],
                        "recipe": {
                            "type": "minecraft:crafting_shapeless",
                            "ingredients": [{"item": "minecraft:iron_ingot"}],
                            "result": {"item": "testmod:gear"},
                        },
                    },
                    {
                        "conditions": [{"type": "forge:mod_loaded", "modid": "testmod"}],
                        "recipe": {
                            "type": "minecraft:crafting_shapeless",
                            "ingredients": [{"item": "minecraft:gold_ingot"}],
                            "result": {"item": "testmod:thing"},
                        },
                    },
                ],
            },
            "data/testmod/recipes/dissolution.json": {
                "type": "industrialforegoing:dissolution_chamber",
                "input": [
                    {"tag": "testmod:ingots"},
                    {"tag": "testmod:ingots"},
                    {"tag": "testmod:ingots"},
                    {"item": "minecraft:iron_ingot"},
                ],
                "output": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/kettle.json": {
                "type": "youkaisfeasts:kettle",
                "input": [
                    {"item": "minecraft:iron_ingot"},
                    {"item": "minecraft:gold_ingot"},
                ],
                "result": {"fluid": "testmod:tea", "amount": 1000},
            },
            "data/testmod/recipes/zeroed.json": {
                "type": "minecraft:crafting_shapeless",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/seq_weights.json": {
                "type": "create:sequenced_assembly",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "loops": 1,
                "sequence": [{"ingredients": [{"item": "testmod:thing"}]}],
                "results": [
                    {"item": "testmod:gear", "chance": 8.0},
                    {"item": "testmod:thing", "chance": 1.0},
                    {"item": "testmod:ingot", "chance": 1.0},
                ],
            },
            "data/testmod/recipes/seq_explicit_one.json": {
                "type": "create:sequenced_assembly",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "loops": 1,
                "sequence": [{"ingredients": [{"item": "testmod:thing"}]}],
                "results": [
                    {"item": "testmod:gear", "chance": 1.0},
                    {"item": "testmod:thing"},
                ],
            },
            "data/testmod/tags/items/ingots.json": {
                "values": ["minecraft:iron_ingot", "testmod:test_ingot"],
            },
            "data/testmod/tags/items/replace_tag.json": {
                "values": ["testmod:test_ingot"],
            },
            "data/ghostmod/recipes/dead.json": {
                "type": "ghostmod:crafting",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "ghostmod:ghost"},
            },
        },
    )
    for mod_id in (
        "apotheosis",
        "bf_blockpack",
        "create",
        "meadow",
        "tconstruct",
        "ad_astra",
        "ars_nouveau",
        "twilightforest",
        "botania",
        "industrialforegoing",
        "youkaisfeasts",
        "createaddition",
        "touhou_little_maid",
    ):
        _jar(
            os.path.join(mods, mod_id + ".jar"),
            {"META-INF/mods.toml": _mods_toml(mod_id)},
        )
    # 排序在 testmod.jar 之后，保证 replace=true 最后生效
    _jar(
        os.path.join(mods, "zz_replace.jar"),
        {
            "META-INF/mods.toml": _mods_toml("zz_replace"),
            "data/testmod/tags/items/replace_tag.json": {
                "replace": True,
                "values": ["othermod:other"],
            },
        },
    )
    _jar(
        os.path.join(mods, "othermod.jar"),
        {
            "META-INF/mods.toml": _mods_toml("othermod"),
            "data/othermod/recipes/other.json": {
                "type": "minecraft:crafting_shapeless",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "othermod:other"},
            },
            "data/testmod/tags/items/ingots.json": {
                "values": ["othermod:other"],
            },
        },
    )

    vanilla = os.path.join(
        root, "libraries", "net", "minecraft", "server", "1.20.1-test"
    )
    os.makedirs(vanilla)
    _jar(
        os.path.join(vanilla, "server-1.20.1-extra.jar"),
        {
            "data/minecraft/tags/items/planks.json": {
                "values": ["minecraft:oak_planks", "minecraft:birch_planks"],
            },
            "data/minecraft/recipes/iron_ingot_from_smelting.json": {
                "type": "minecraft:smelting",
                "ingredient": {"item": "minecraft:iron_ore"},
                "result": "minecraft:iron_ingot",
                "cookingtime": 200,
            },
        },
    )
    forge = os.path.join(
        root, "libraries", "net", "minecraftforge", "forge", "1.20.1-test"
    )
    os.makedirs(forge)
    _jar(
        os.path.join(forge, "forge-1.20.1-universal.jar"),
        {
            "data/forge/tags/items/ingots/iron.json": {
                "values": ["minecraft:iron_ingot"],
            },
        },
    )

    datapacks = os.path.join(root, "world", "datapacks")
    os.makedirs(datapacks)
    _jar(
        os.path.join(datapacks, "pack.zip"),
        {
            "data/pack/recipes/override.json": {
                "type": "minecraft:crafting_shapeless",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "pack:thing"},
            },
            "data/pack/tags/items/gears.json": {"values": ["testmod:gear"]},
        },
    )

    kubejs = os.path.join(root, "kubejs", "data", "kubejs", "recipes")
    os.makedirs(kubejs)
    with open(os.path.join(kubejs, "kjs.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "type": "minecraft:crafting_shapeless",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"item": "kubejs:thing"},
            },
            fh,
        )
    # KubeJS 覆盖 testmod 的配方：禁用（forge:false）/ 空（{}）/ 多叶换单叶
    kubejs_mod = os.path.join(root, "kubejs", "data", "testmod", "recipes")
    os.makedirs(kubejs_mod)
    overrides = {
        "overridden.json": {
            "type": "minecraft:crafting_shaped",
            "conditions": [{"type": "forge:false"}],
            "pattern": ["II"],
            "key": {"I": {"item": "minecraft:iron_ingot"}},
            "result": {"item": "testmod:gear"},
        },
        "emptied.json": {},
        "multi.json": {
            "type": "minecraft:crafting_shapeless",
            "ingredients": [{"item": "minecraft:iron_ingot"}],
            "result": {"item": "testmod:gear"},
        },
    }
    for name, payload in overrides.items():
        with open(os.path.join(kubejs_mod, name), "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
    # 0 字节覆盖：解析失败也代表该配方不存在
    with open(os.path.join(kubejs_mod, "zeroed.json"), "w", encoding="utf-8"):
        pass


def _row(item_id, name_zh, name_en=None, kind="item"):
    ns, _, path = item_id.partition(":")
    return {
        "id": item_id,
        "namespace": ns,
        "path": path,
        "kind": kind,
        "has_item": 1,
        "has_item_guess": 0,
        "name_en": name_en or name_zh,
        "name_zh": name_zh,
        "zh_source": "test",
        "mod_name": ns,
    }


def _make_items_db(db_path):
    rows = [
        _row("minecraft:iron_ingot", "铁锭", "Iron Ingot"),
        _row("minecraft:iron_block", "铁块", "Block of Iron"),
        _row("minecraft:iron_ore", "铁矿石", "Iron Ore"),
        _row("testmod:test_ingot", "测试锭", "Test Ingot"),
        _row("testmod:ingot", "测试锭", "Test Ingot 2"),
        _row("testmod:gear", "测试齿轮", "Test Gear"),
        _row("testmod:thing", "测试物", "Test Thing"),
        _row("othermod:other", "其他物", "Other"),
        _row("pack:thing", "数据包物", "Pack Thing"),
        _row("kubejs:thing", "脚本物", "KubeJS Thing"),
    ]
    store.write(
        db_path,
        rows,
        {
            "schema_version": store.SCHEMA_VERSION,
            "build_time": "test",
            "stats": {"kubejs_hint": False},
        },
    )


class RecipeScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.server = os.path.join(self.root, "server")
        _make_server(self.server)
        self.db = os.path.join(self.root, "items.db")
        _make_items_db(self.db)
        self.scan = recipes.scan(self.server)
        store.write_recipes(
            self.db, list(self.scan.recipes.values()), self.scan.item_tags
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_scan_counts_and_sources(self):
        self.assertIn("testmod:shaped", self.scan.recipes)
        self.assertIn("pack:override", self.scan.recipes)
        self.assertIn("kubejs:kjs", self.scan.recipes)
        self.assertGreaterEqual(self.scan.stats["count"], 8)
        self.assertGreaterEqual(self.scan.stats["types"], 4)

    def test_dead_recipe_filtered(self):
        self.assertNotIn("ghostmod:dead", self.scan.recipes)
        self.assertEqual(self.scan.stats["dead"], 1)

    def test_shaped_merges_counts(self):
        rec = self.scan.recipes["testmod:shaped"]
        iron = [i for i in rec["inputs"] if i["ref"] == "minecraft:iron_ingot"]
        self.assertEqual(len(iron), 1)
        self.assertEqual(iron[0]["count"], 9)

    def test_smelting_string_result_and_meta(self):
        rec = self.scan.recipes["testmod:smelting"]
        self.assertEqual(rec["outputs"][0]["ref"], "minecraft:iron_ingot")
        self.assertEqual(rec["time_ticks"], 200)
        self.assertAlmostEqual(rec["xp"], 0.7)

    def test_conditional_false_skipped(self):
        rec = self.scan.recipes["testmod:conditional"]
        self.assertEqual(rec["outputs"][0]["ref"], "testmod:thing")
        for other in self.scan.recipes.values():
            for out in other["outputs"]:
                self.assertNotEqual(out["ref"], "this_item:does_not_exist")

    def test_conditional_unknown_marked(self):
        rec = self.scan.recipes["testmod:unknown_cond"]
        self.assertEqual(rec["conditional"], "unknown")
        self.assertGreaterEqual(self.scan.stats["conditional_unknown"], 1)

    def test_tag_expansion(self):
        self.assertIn(("testmod:ingots", "minecraft:iron_ingot"), self.scan.item_tags)
        self.assertIn(("testmod:ingots", "testmod:test_ingot"), self.scan.item_tags)
        self.assertIn(("pack:gears", "testmod:gear"), self.scan.item_tags)

    def test_unparsed_keeps_raw_json(self):
        rec = self.scan.recipes["testmod:unknown"]
        self.assertEqual(rec["parsed"], 0)
        self.assertTrue(rec["raw_json"])
        self.assertGreaterEqual(self.scan.stats["unparsed"], 1)

    def test_special_salvaging(self):
        rec = self.scan.recipes["testmod:salvaging"]
        out = rec["outputs"][0]
        self.assertEqual(out["ref"], "testmod:ingot")
        self.assertEqual((out["count_min"], out["count_max"]), (1, 3))

    def test_write_recipes_idempotent(self):
        store.write_recipes(
            self.db, list(self.scan.recipes.values()), self.scan.item_tags
        )
        with store._connect(self.db) as conn:
            count = conn.execute("SELECT COUNT(*) FROM recipe").fetchone()[0]
        self.assertEqual(count, len(self.scan.recipes))

    def test_tag_merge_and_replace(self):
        self.assertIn(("testmod:ingots", "othermod:other"), self.scan.item_tags)
        self.assertIn(("testmod:replace_tag", "othermod:other"), self.scan.item_tags)
        self.assertNotIn(
            ("testmod:replace_tag", "testmod:test_ingot"), self.scan.item_tags
        )

    def test_forge_and_vanilla_tags(self):
        self.assertIn(
            ("forge:ingots/iron", "minecraft:iron_ingot"), self.scan.item_tags
        )
        self.assertIn(("minecraft:planks", "minecraft:oak_planks"), self.scan.item_tags)
        self.assertIn("minecraft:iron_ingot_from_smelting", self.scan.recipes)

    def test_meadow_conditional_singular(self):
        rec = self.scan.recipes["testmod:meadow_cond"]
        self.assertEqual(rec["outputs"][0]["ref"], "testmod:gear")
        self.assertEqual(rec["outputs"][0]["count_min"], 2)

    def test_stonecutting_dict_result(self):
        rec = self.scan.recipes["testmod:stonecut_dict"]
        self.assertEqual(rec["outputs"][0]["ref"], "testmod:gear")
        self.assertEqual(rec["outputs"][0]["count_min"], 2)

    def test_bf_shaped_inputs(self):
        rec = self.scan.recipes["testmod:bf_shaped"]
        iron = [i for i in rec["inputs"] if i["ref"] == "minecraft:iron_ingot"]
        self.assertEqual(iron[0]["count"], 2)

    def test_sequenced_assembly_transitional_and_loops(self):
        rec = self.scan.recipes["testmod:seq"]
        refs = {(i["ref"], i["count"]) for i in rec["inputs"]}
        self.assertIn(("minecraft:iron_ingot", 1), refs)
        self.assertIn(("minecraft:gold_ingot", 3), refs)
        self.assertNotIn("testmod:thing", {i["ref"] for i in rec["inputs"]})
        self.assertAlmostEqual(rec["outputs"][0]["chance"], 1.0)

    def test_malformed_recipe_isolated(self):
        self.assertGreaterEqual(self.scan.stats["parse_fail"], 1)
        self.assertNotIn("testmod:bad", self.scan.recipes)
        self.assertTrue(any("抽取失败" in w for w in self.scan.warnings))

    def test_byproducts_extracted(self):
        rec = self.scan.recipes["testmod:byproducts"]
        self.assertIn("testmod:ingot", {o["ref"] for o in rec["outputs"]})

    def test_output_item_wins_over_nbt_id(self):
        rec = self.scan.recipes["testmod:enchanted"]
        self.assertEqual([o["ref"] for o in rec["outputs"]], ["minecraft:enchanted_book"])

    def test_output_nbt_only_falls_back(self):
        rec = self.scan.recipes["testmod:nbt_only"]
        self.assertEqual([o["ref"] for o in rec["outputs"]], ["testmod:gear"])

    def test_array_input_takes_first(self):
        rec = self.scan.recipes["testmod:array_input"]
        self.assertIn("minecraft:iron_ingot", {i["ref"] for i in rec["inputs"]})

    def test_top_level_list_ingredient(self):
        rec = self.scan.recipes["testmod:list_ingredient"]
        self.assertEqual([i["ref"] for i in rec["inputs"]], ["minecraft:iron_ore"])

    def test_top_level_list_input(self):
        rec = self.scan.recipes["testmod:list_input"]
        self.assertEqual([i["ref"] for i in rec["inputs"]], ["minecraft:iron_ingot"])

    def test_top_level_list_pattern_item(self):
        rec = self.scan.recipes["testmod:list_pattern_item"]
        self.assertEqual([i["ref"] for i in rec["inputs"]], ["testmod:ingots"])

    def test_top_level_list_cast(self):
        rec = self.scan.recipes["testmod:list_cast"]
        refs = {i["ref"] for i in rec["inputs"]}
        self.assertIn("minecraft:iron_ingot", refs)
        self.assertIn("testmod:molten", refs)

    def test_nested_ingredient_in_ingredients(self):
        rec = self.scan.recipes["testmod:nested_ingredient"]
        self.assertEqual(
            [i["ref"] for i in rec["inputs"]], ["testmod:gear", "testmod:ingots"]
        )

    def test_nested_ingredient_in_inputs(self):
        rec = self.scan.recipes["testmod:nested_inputs"]
        self.assertEqual(
            [i["ref"] for i in rec["inputs"]], ["testmod:gear", "testmod:ingots"]
        )

    def test_book_upgrade_ignores_pattern_key(self):
        rec = self.scan.recipes["testmod:pattern_plus_ingredients"]
        self.assertEqual([i["ref"] for i in rec["inputs"]], ["minecraft:iron_ingot"])

    def test_uncrafting_uses_ingredient_not_pattern(self):
        rec = self.scan.recipes["testmod:uncrafting"]
        self.assertEqual([i["ref"] for i in rec["inputs"]], ["testmod:gear"])

    def test_sequenced_assembly_chance_is_weight(self):
        rec = self.scan.recipes["testmod:seq_explicit_one"]
        chances = {o["ref"]: o["chance"] for o in rec["outputs"]}
        self.assertAlmostEqual(chances["testmod:gear"], 0.5)
        self.assertAlmostEqual(chances["testmod:thing"], 0.5)

    def test_sequenced_assembly_weights_normalized(self):
        rec = self.scan.recipes["testmod:seq_weights"]
        chances = {o["ref"]: o["chance"] for o in rec["outputs"]}
        self.assertAlmostEqual(chances["testmod:gear"], 0.8)
        self.assertAlmostEqual(chances["testmod:thing"], 0.1)
        self.assertAlmostEqual(chances["testmod:ingot"], 0.1)

    def test_multi_slot_input_keeps_all_slots(self):
        rec = self.scan.recipes["testmod:dissolution"]
        slots = {(i["kind"], i["ref"]): i["count"] for i in rec["inputs"]}
        self.assertEqual(slots[("tag", "testmod:ingots")], 3)
        self.assertEqual(slots[("item", "minecraft:iron_ingot")], 1)

    def test_kettle_input_slots_not_alternatives(self):
        rec = self.scan.recipes["testmod:kettle"]
        self.assertEqual(
            [i["ref"] for i in rec["inputs"]],
            ["minecraft:iron_ingot", "minecraft:gold_ingot"],
        )

    def test_zero_byte_override_removes_old(self):
        self.assertNotIn("testmod:zeroed", self.scan.recipes)

    def test_kubejs_disabled_override_removes_old(self):
        self.assertNotIn("testmod:overridden", self.scan.recipes)

    def test_kubejs_empty_override_removes_old(self):
        self.assertNotIn("testmod:emptied", self.scan.recipes)

    def test_kubejs_override_replaces_multi_leaf(self):
        self.assertIn("testmod:multi", self.scan.recipes)
        self.assertNotIn("testmod:multi#1", self.scan.recipes)
        self.assertNotIn("testmod:multi#2", self.scan.recipes)


class RecipeQueryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.server = os.path.join(self.root, "server")
        _make_server(self.server)
        self.db = os.path.join(self.root, "items.db")
        _make_items_db(self.db)
        scan = recipes.scan(self.server)
        store.write_recipes(self.db, list(scan.recipes.values()), scan.item_tags)

    def tearDown(self):
        self.tmp.cleanup()

    def test_howto_by_chinese_name(self):
        text = recipe_query.search(self.db, "铁块", "howto")
        self.assertIn("工作台", text)
        self.assertIn("铁块", text)

    def test_howto_smelting_meta(self):
        text = recipe_query.search(self.db, "minecraft:iron_ingot", "howto")
        self.assertIn("熔炉", text)
        self.assertIn("200 tick", text)
        self.assertIn("0.7 经验", text)

    def test_uses_matches_tag_input(self):
        text = recipe_query.search(self.db, "minecraft:iron_ingot", "uses", limit=20)
        self.assertIn("测试齿轮", text)
        self.assertIn("#testmod:ingots", text)

    def test_uses_unparsed_note(self):
        text = recipe_query.search(self.db, "testmod:thing", "uses")
        self.assertIn("暂未解析", text)

    def test_ambiguous_name_returns_candidates(self):
        text = recipe_query.search(self.db, "测试锭", "howto")
        self.assertIn("匹配到多个物品", text)

    def test_not_found(self):
        text = recipe_query.search(self.db, "不存在的东西", "howto")
        self.assertIn("未找到物品", text)

    def test_limit(self):
        text = recipe_query.search(self.db, "minecraft:iron_ingot", "uses", limit=1)
        recipe_lines = [line for line in text.splitlines() if line.startswith("- ")]
        self.assertEqual(len(recipe_lines), 1)

    def test_howto_distinct_outputs(self):
        rows = recipe_query._howto(self.db, "testmod:gear")
        dup = [r for r in rows if r["recipe_id"] == "testmod:dup_output"]
        self.assertEqual(len(dup), 1)

    def test_howto_matches_tag_output(self):
        text = recipe_query.search(self.db, "minecraft:iron_ingot", "howto", limit=20)
        self.assertIn("#testmod:ingots", text)

    def test_case_insensitive_english_name(self):
        text = recipe_query.search(self.db, "iron ingot", "howto")
        self.assertNotIn("匹配到多个物品", text)
        self.assertIn("熔炉", text)

    def test_group_limits_two_per_type(self):
        rows = []
        for idx in range(9):
            rows.append(
                {
                    "id": idx,
                    "recipe_id": "r%d" % idx,
                    "recipe_type": "type%d" % (idx % 3),
                    "time_ticks": None,
                    "xp": None,
                    "conditional": "passed",
                    "parsed": 1,
                }
            )
        selected, total, types = recipe_query._group(rows)
        self.assertEqual((total, types), (9, 3))
        self.assertEqual(len(selected), 6)

    def test_format_rebuild_includes_recipes(self):
        text = kb_query.format_rebuild(
            {
                "elapsed": 1.0,
                "total": 1,
                "kinds": {},
                "zh": {},
                "scan": {},
                "vanilla": {},
                "cfpa": {},
                "giveable": 0,
                "give_zh": {},
                "recipes": {
                    "status": "published",
                    "count": 10,
                    "types": 3,
                    "inputs": 20,
                    "outputs": 12,
                    "tags": 4,
                    "unparsed": 1,
                    "dead": 2,
                },
            }
        )
        self.assertIn("配方：10 条 / 3 种类型", text)


if __name__ == "__main__":
    unittest.main()
