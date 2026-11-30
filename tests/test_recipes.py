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
            "data/testmod/recipes/thermal_fractional.json": {
                "type": "thermal:sawmill",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:thermal_fractional", "chance": 4.5},
            },
            "data/testmod/recipes/thermal_count.json": {
                "type": "thermal:pulverizer",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:thermal_count", "count": 2, "chance": 4.5},
            },
            "data/testmod/recipes/thermal_integer.json": {
                "type": "thermal:smelter",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:thermal_integer", "chance": 6.0},
            },
            "data/testmod/recipes/thermal_regular.json": {
                "type": "thermal:centrifuge",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:thermal_regular", "chance": 0.5},
            },
            "data/testmod/recipes/chance_clamp.json": {
                "type": "testmod:smelt",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:gear", "chance": 8.0},
            },
            "data/testmod/recipes/insolator_default.json": {
                "type": "thermal:insolator",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:insolator_default"},
            },
            "data/testmod/recipes/insolator_mod.json": {
                "type": "thermal:insolator",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:insolator_mod"},
                "water_mod": 0.5,
            },
            "data/testmod/recipes/insolator_explicit.json": {
                "type": "thermal:insolator",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:insolator_explicit"},
                "water": 101,
                "water_mod": 0.5,
            },
            "data/testmod/recipes/insolator_existing_fluid.json": {
                "type": "thermal:insolator",
                "ingredients": [
                    {"item": "minecraft:iron_ingot"},
                    {"fluid": "testmod:water", "amount": 125},
                ],
                "result": {"item": "testmod:insolator_existing_fluid"},
                "water_mod": 2.0,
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
            "data/testmod/recipes/list_fluid.json": {
                "type": "tconstruct:casting_table",
                "cast": {"item": "minecraft:iron_ingot"},
                "fluid": [
                    {"tag": "testmod:molten", "amount": 250},
                    {"fluid": "testmod:water", "amount": 250},
                ],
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
            "data/testmod/recipes/root_fluid_out.json": {
                "type": "testmod:press",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "fluid": "testmod:juice",
                "fluid_amount": 250,
            },
            "data/testmod/recipes/unknown_fluid.json": {
                "type": "testmod:press",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "fluid": "testmod:juice",
            },
            "data/testmod/recipes/root_fluid_in.json": {
                "type": "testmod:fill",
                "fluid": {"tag": "testmod:fluids", "amount": 500},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/empty_fluid.json": {
                "type": "testmod:ferment",
                "inputFluid": {"amount": 0, "fluid": "minecraft:empty"},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/fermenter.json": {
                "type": "immersiveengineering:fermenter",
                "fluid": {"fluid": "testmod:ethanol", "amount": 80},
                "input": {"item": "minecraft:iron_ingot"},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/fluid_out.json": {
                "type": "testmod:melter",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {"fluid": "testmod:molten_iron", "amount": 1000},
            },
            "data/testmod/recipes/fluid_tag_in.json": {
                "type": "testmod:infuser",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "input": {"fluid": {"tag": "testmod:fluids", "amount": 500}},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/fluid_amount_tag.json": {
                "type": "testmod:fluid_machine",
                "input": {"amount": 125, "tag": "testmod:fluids"},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/fluid_named.json": {
                "type": "testmod:fluid_machine",
                "input": {"fluid": {"name": "testmod:molten_gold", "amount": 100}},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/input_fluid_snbt.json": {
                "type": "testmod:fluid_machine",
                "inputFluid": '{Amount:250,FluidName:"testmod:latex"}',
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/explicit_fluid_io.json": {
                "type": "testmod:fluid_machine",
                "fluidInput": {"fluid": "testmod:water", "amount": 250},
                "fluidOutput": {"fluid": "testmod:steam", "amount": 100},
            },
            "data/testmod/recipes/create_filling.json": {
                "type": "create:filling",
                "ingredients": [
                    {"item": "minecraft:iron_ingot"},
                    {"fluidTag": "testmod:fluids", "amount": 250},
                ],
                "results": [{"item": "testmod:gear"}],
            },
            "data/testmod/recipes/thermal_fluid_tag.json": {
                "type": "thermal:bottler",
                "ingredients": [
                    {"item": "minecraft:iron_ingot"},
                    {"fluid_tag": "testmod:fluids", "amount": 200},
                ],
                "result": [{"item": "testmod:gear"}],
            },
            "data/testmod/recipes/ie_refinery.json": {
                "type": "immersiveengineering:refinery",
                "input0": {"tag": "testmod:fluids", "amount": 8},
                "input1": {"fluid": "testmod:water", "amount": 8},
                "result": {"fluid": "testmod:biodiesel", "amount": 16},
            },
            "data/testmod/recipes/pnc_thermo.json": {
                "type": "pneumaticcraft:thermo_plant",
                "fluid_input": {"fluid": "testmod:water", "amount": 100},
                "item_input": {"item": "minecraft:coal"},
                "fluid_output": {"fluid": "testmod:plastic", "amount": 1000},
                "temperature": {"min_temp": 373},
            },
            "data/testmod/recipes/amadron_buy.json": {
                "type": "pneumaticcraft:amadron",
                "input": {"type": "FLUID", "id": "testmod:water", "amount": 5000},
                "output": {"type": "ITEM", "id": "minecraft:emerald", "amount": 2},
            },
            "data/testmod/recipes/amadron_sell.json": {
                "type": "pneumaticcraft:amadron",
                "input": {"type": "ITEM", "id": "minecraft:emerald", "amount": 5},
                "output": {"type": "FLUID", "id": "testmod:lubricant", "amount": 1000},
            },
            "data/testmod/recipes/iep_coker.json": {
                "type": "immersivepetroleum:coker",
                "input": {"item": "minecraft:iron_ingot"},
                "inputfluid": {"tag": "testmod:fluids", "amount": 125},
                "result": {"item": "testmod:gear"},
                "resultfluid": {"fluid": "testmod:diesel", "amount": 27},
                "secondary_result": {"item": "testmod:thing", "chance": "0.05"},
            },
            "data/testmod/recipes/iep_hydrotreater.json": {
                "type": "immersivepetroleum:hydrotreater",
                "input": {"tag": "testmod:naphtha", "amount": 100},
                "secondary_input": {"tag": "testmod:fluids", "amount": 5},
                "result": {"fluid": "testmod:plastic", "amount": 1000},
                "secondary_result": {"item": "testmod:thing", "chance": "0.05"},
            },
            "data/testmod/recipes/tconstruct_name.json": {
                "type": "tconstruct:alloy",
                "inputs": [
                    {"name": "testmod:molten_gold", "amount": 90},
                    {"name": "testmod:molten_iron", "amount": 90},
                ],
                "result": {"name": "testmod:molten_brass", "amount": 180},
            },
            "data/testmod/recipes/cyclic_mix.json": {
                "type": "cyclic:solidifier",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "mix": {"tag": "testmod:molten", "count": 1000},
                "result": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/cyclic_priority.json": {
                "type": "cyclic:melter",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "result": {
                    "fluid": "testmod:water",
                    "fluidTag": "testmod:fluids",
                    "count": 1000,
                },
            },
            "data/testmod/recipes/if_fluid_extractor.json": {
                "type": "industrialforegoing:fluid_extractor",
                "input": {"item": "minecraft:acacia_log"},
                "output": '{Amount:4,FluidName:"testmod:latex"}',
                "result": "minecraft:stripped_acacia_log",
            },
            "data/testmod/recipes/dissolution_fluid.json": {
                "type": "industrialforegoing:dissolution_chamber",
                "input": [{"item": "minecraft:iron_ingot"}],
                "inputFluid": '{Amount:300,FluidName:"testmod:water"}',
                "output": {"item": "testmod:gear"},
                "outputFluid": '{Amount:150,FluidName:"testmod:steam"}',
            },
            "data/testmod/recipes/fermentation_fluid.json": {
                "type": "youkaisfeasts:simple_fermentation",
                "ingredients": [{"item": "minecraft:iron_ingot"}],
                "inputFluid": {"amount": 0, "fluid": "minecraft:empty"},
                "outputFluid": {"amount": 500, "fluid": "testmod:tea"},
                "results": [{"item": "testmod:gear"}],
            },
            "data/testmod/recipes/ad_astra_ratio.json": {
                "type": "ad_astra:oxygen_conversion",
                "input": "minecraft:water",
                "output": "testmod:oxygen",
                "conversion_ratio": 0.05,
            },
            "data/testmod/recipes/ad_astra_fuel_ratio.json": {
                "type": "ad_astra:fuel_conversion",
                "input": "#testmod:fluids",
                "output": "testmod:fuel",
            },
            "data/testmod/recipes/ad_astra_cryo_ratio.json": {
                "type": "ad_astra:cryo_fuel_conversion",
                "input": {"item": "testmod:ice_shard"},
                "output": "testmod:cryo_fuel",
                "conversion_ratio": 0.025,
            },
            "data/testmod/recipes/ad_astra_cryo_tag.json": {
                "type": "ad_astra:cryo_fuel_conversion",
                "input": {"tag": "testmod:ice"},
                "output": "testmod:cryo_fuel",
                "conversion_ratio": 0.001,
            },
            "data/testmod/recipes/ad_astra_refining.json": {
                "type": "ad_astra:refining",
                "input": {
                    "ingredient": {"tag": "testmod:fluids"},
                    "millibuckets": 5,
                },
                "result": {"fluid": "testmod:refined_fuel", "millibuckets": 5},
            },
            "data/testmod/recipes/ad_astra_cryo_freezing.json": {
                "type": "ad_astra:cryo_freezing",
                "ingredient": {"item": "testmod:ice_shard"},
                "result": {"fluid": "testmod:frozen_fuel", "millibuckets": 1},
            },
            "data/testmod/recipes/ae2_entropy_snowball.json": {
                "type": "ae2:entropy",
                "input": {"fluid": {"id": "minecraft:flowing_water"}},
                "mode": "cool",
                "output": {"drops": [{"item": "minecraft:snowball"}]},
            },
            "data/testmod/recipes/ae2_entropy_grass.json": {
                "type": "ae2:entropy",
                "input": {"block": {"id": "minecraft:grass_block"}},
                "mode": "cool",
                "output": {"block": {"id": "minecraft:dirt"}},
            },
            "data/testmod/recipes/ae2_entropy_bricks.json": {
                "type": "ae2:entropy",
                "input": {"block": {"id": "minecraft:stone_bricks"}},
                "mode": "cool",
                "output": {"block": {"id": "minecraft:cracked_stone_bricks"}},
            },
            "data/testmod/recipes/ae2_entropy_stone.json": {
                "type": "ae2:entropy",
                "input": {"block": {"id": "minecraft:stone"}},
                "mode": "cool",
                "output": {"block": {"id": "minecraft:cobblestone"}},
            },
            "data/testmod/recipes/ae2_entropy_cobble.json": {
                "type": "ae2:entropy",
                "input": {"block": {"id": "minecraft:cobblestone"}},
                "mode": "cool",
                "output": {"block": {"id": "minecraft:stone"}},
            },
            "data/testmod/recipes/ae2_entropy_lava.json": {
                "type": "ae2:entropy",
                "input": {"fluid": {"id": "minecraft:lava"}},
                "mode": "cool",
                "output": {"block": {"id": "minecraft:obsidian"}},
            },
            "data/testmod/recipes/ae2_entropy_ice.json": {
                "type": "ae2:entropy",
                "input": {"fluid": {"id": "minecraft:water"}},
                "mode": "cool",
                "output": {"block": {"id": "minecraft:ice"}},
            },
            "data/testmod/recipes/ae2_entropy_air.json": {
                "type": "ae2:entropy",
                "input": {"fluid": {"id": "minecraft:water"}},
                "mode": "heat",
                "output": {"block": {"id": "minecraft:air"}},
            },
            "data/testmod/recipes/ae2_entropy_ice_water.json": {
                "type": "ae2:entropy",
                "input": {"block": {"id": "minecraft:ice"}},
                "mode": "heat",
                "output": {"fluid": {"id": "minecraft:flowing_water"}},
            },
            "data/testmod/recipes/ae2_entropy_snow_water.json": {
                "type": "ae2:entropy",
                "input": {"block": {"id": "minecraft:snow"}},
                "mode": "heat",
                "output": {"fluid": {"id": "minecraft:flowing_water"}},
            },
            "data/testmod/recipes/ae2_entropy_states.json": {
                "type": "ae2:entropy",
                "input": {
                    "block": {
                        "id": "testmod:entropy_input",
                        "properties": {"snowy": "true"},
                    },
                    "fluid": {"id": "testmod:water"},
                },
                "mode": "heat",
                "output": {
                    "block": {
                        "id": "testmod:entropy_block",
                        "properties": {"snowy": "false"},
                    },
                    "fluid": {"id": "testmod:steam"},
                    "drops": [{"id": "testmod:entropy_drop", "count": 2}],
                },
            },
            "data/testmod/recipes/material_table.json": {
                "type": "tconstruct:material",
                "ingredient": {"item": "minecraft:iron_ingot"},
                "material": "testmod:iron",
                "value": 1,
            },
            "data/testmod/recipes/coe_extracting.json": {
                "type": "createoreexcavation:extracting",
                "output": {"fluid": "testmod:water", "amount": 500},
                "weight": 10,
            },
            "data/testmod/recipes/thermal_fuel.json": {
                "type": "thermal:compression_fuel",
                "ingredient": {"fluid_tag": "testmod:fluids", "amount": 1000},
                "energy": 10000,
            },
            "data/testmod/recipes/mek_reaction.json": {
                "type": "mekanism:reaction",
                "fluidInput": {"tag": "testmod:fluids", "amount": 25},
                "gasInput": {"gas": "testmod:oxygen", "amount": 25},
                "itemInput": {
                    "amount": 8,
                    "ingredient": {"tag": "testmod:ingots"},
                },
                "gasOutput": {"gas": "testmod:hydrogen", "amount": 25},
                "itemOutput": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/mek_sawing_amount.json": {
                "type": "mekanism:sawing",
                "itemInput": {
                    "amount": 9,
                    "ingredient": {"item": "minecraft:iron_ingot"},
                },
                "output": {"item": "testmod:gear"},
            },
            "data/testmod/recipes/mek_washing.json": {
                "type": "mekanism:washing",
                "fluidInput": {"tag": "testmod:fluids", "amount": 5},
                "slurryInput": {"slurry": "testmod:dirty_copper", "amount": 1},
                "output": {"slurry": "testmod:clean_copper", "amount": 1},
            },
            "data/testmod/recipes/rotary.json": {
                "type": "mekanism:rotary",
                "fluidInput": {"tag": "testmod:fluids", "amount": 1},
                "fluidOutput": {"fluid": "testmod:water", "amount": 1},
                "gasInput": {"gas": "testmod:steam_gas", "amount": 1},
                "gasOutput": {"gas": "testmod:steam_gas", "amount": 1},
            },
            "data/testmod/recipes/rotary_gas_tag.json": {
                "type": "mekanism:rotary",
                "fluidInput": {"tag": "testmod:fluids", "amount": 1},
                "fluidOutput": {"fluid": "mekanismgenerators:deuterium", "amount": 1},
                "gasInput": {"tag": "mekanism:deuterium", "amount": 1},
                "gasOutput": {"gas": "mekanismgenerators:deuterium", "amount": 1},
            },
            "data/testmod/recipes/rotary_disabled.json": {
                "type": "mekanism:rotary",
                "fluidInput": {"fluid": "testmod:water", "amount": 1},
                "fluidOutput": {"fluid": "testmod:steam", "amount": 1},
                "gasInput": {"gas": "testmod:steam_gas", "amount": 1},
                "gasOutput": {"gas": "testmod:steam_gas", "amount": 1},
            },
            "data/testmod/recipes/rotary_empty.json": {
                "type": "mekanism:rotary",
                "fluidInput": {"fluid": "testmod:water", "amount": 1},
                "fluidOutput": {"fluid": "testmod:steam", "amount": 1},
                "gasInput": {"gas": "testmod:steam_gas", "amount": 1},
                "gasOutput": {"gas": "testmod:steam_gas", "amount": 1},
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
            "data/testmod/tags/items/ice.json": {
                "values": ["testmod:ice_shard"],
            },
            "data/testmod/tags/items/replace_tag.json": {
                "values": ["testmod:test_ingot"],
            },
            "data/testmod/tags/items/fluids.json": {
                "values": ["testmod:gear"],
            },
            "data/testmod/tags/fluids/fluids.json": {
                "values": ["testmod:water"],
            },
            "data/testmod/tags/fluids/molten.json": {
                "values": ["testmod:molten_gold"],
            },
            "data/mekanism/tags/mekanism/gas/deuterium.json": {
                "values": ["mekanismgenerators:deuterium"],
            },
            "data/mekanism/tags/mekanism/infuse_type/deuterium.json": {
                "values": ["testmod:not_a_gas"],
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
        "ae2",
        "ars_nouveau",
        "twilightforest",
        "botania",
        "industrialforegoing",
        "youkaisfeasts",
        "createaddition",
        "touhou_little_maid",
        "immersiveengineering",
        "immersivepetroleum",
        "pneumaticcraft",
        "thermal",
        "cyclic",
        "createoreexcavation",
        "mekanism",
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
        "rotary_disabled.json": {
            "type": "mekanism:rotary",
            "conditions": [{"type": "forge:false"}],
            "fluidInput": {"fluid": "testmod:water", "amount": 1},
            "fluidOutput": {"fluid": "testmod:steam", "amount": 1},
            "gasInput": {"gas": "testmod:steam_gas", "amount": 1},
            "gasOutput": {"gas": "testmod:steam_gas", "amount": 1},
        },
        "rotary_empty.json": {},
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
        _row("minecraft:water", "水", "Water", kind="fluid"),
        _row("testmod:test_ingot", "测试锭", "Test Ingot"),
        _row("testmod:ingot", "测试锭", "Test Ingot 2"),
        _row("testmod:gear", "测试齿轮", "Test Gear"),
        _row("testmod:thermal_fractional", "保底分数产物", "Thermal Fractional"),
        _row("testmod:thermal_count", "保底多份产物", "Thermal Count"),
        _row("testmod:thermal_integer", "保底整数产物", "Thermal Integer"),
        _row("testmod:thermal_regular", "普通概率产物", "Thermal Regular"),
        _row("testmod:insolator_default", "默认水产物", "Insolator Default"),
        _row("testmod:insolator_mod", "修正水产物", "Insolator Mod"),
        _row("testmod:insolator_explicit", "显式水产物", "Insolator Explicit"),
        _row("testmod:insolator_existing_fluid", "已有流体产物", "Insolator Existing"),
        _row("testmod:thing", "测试物", "Test Thing"),
        _row("othermod:other", "其他物", "Other"),
        _row("pack:thing", "数据包物", "Pack Thing"),
        _row("kubejs:thing", "脚本物", "KubeJS Thing"),
        _row("testmod:water", "测试水", "Test Water", kind="fluid"),
        _row("testmod:steam", "测试蒸汽", "Test Steam", kind="fluid"),
        _row("testmod:plastic", "测试塑料", "Test Plastic", kind="fluid"),
        _row("testmod:lubricant", "测试润滑油", "Test Lubricant", kind="fluid"),
        _row("testmod:molten_brass", "测试熔融黄铜", "Test Molten Brass", kind="fluid"),
        _row("testmod:diesel", "测试柴油", "Test Diesel", kind="fluid"),
        _row("testmod:tea", "测试茶", "Test Tea", kind="fluid"),
        _row("testmod:oxygen", "测试氧气", "Test Oxygen", kind="fluid"),
        _row("testmod:fuel", "测试燃料", "Test Fuel", kind="fluid"),
        _row("testmod:cryo_fuel", "测试冷冻燃料", "Test Cryo Fuel", kind="fluid"),
        _row("testmod:ice_shard", "测试冰晶", "Test Ice Shard"),
        _row("testmod:refined_fuel", "测试精炼燃料", "Test Refined Fuel", kind="fluid"),
        _row("testmod:frozen_fuel", "测试冰冻燃料", "Test Frozen Fuel", kind="fluid"),
        _row("minecraft:flowing_water", "流动水", "Flowing Water", kind="fluid"),
        _row("minecraft:snowball", "雪球", "Snowball"),
        _row("minecraft:grass_block", "草方块", "Grass Block", kind="block"),
        _row("minecraft:dirt", "泥土", "Dirt", kind="block"),
        _row("minecraft:ice", "冰", "Ice", kind="block"),
        _row("minecraft:air", "空气", "Air", kind="block"),
        _row("minecraft:lava", "熔岩", "Lava", kind="fluid"),
        _row("minecraft:obsidian", "黑曜石", "Obsidian", kind="block"),
        _row("testmod:entropy_input", "相变输入方块", "Entropy Input", kind="block"),
        _row("testmod:entropy_block", "相变输出方块", "Entropy Block", kind="block"),
        _row("testmod:entropy_drop", "相变掉落物", "Entropy Drop"),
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
            self.db,
            list(self.scan.recipes.values()),
            self.scan.item_tags,
            self.scan.fluid_tags,
            self.scan.gas_tags,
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
            self.db,
            list(self.scan.recipes.values()),
            self.scan.item_tags,
            self.scan.fluid_tags,
            self.scan.gas_tags,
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

    def test_thermal_chance_preserves_raw_count_and_chance(self):
        expected = {
            "testmod:thermal_fractional": (1, 1, 4.5),
            "testmod:thermal_count": (2, 2, 4.5),
            "testmod:thermal_integer": (1, 1, 6.0),
            "testmod:thermal_regular": (1, 1, 0.5),
            "testmod:chance_clamp": (1, 1, 1.0),
        }
        for recipe_id, values in expected.items():
            with self.subTest(recipe_id=recipe_id):
                out = self.scan.recipes[recipe_id]["outputs"][0]
                self.assertEqual(
                    (out["count_min"], out["count_max"], out["chance"]), values
                )

    def test_insolator_implicit_water(self):
        expected = {
            "testmod:insolator_default": 500,
            "testmod:insolator_mod": 250,
            "testmod:insolator_explicit": 50,
        }
        for recipe_id, count in expected.items():
            with self.subTest(recipe_id=recipe_id):
                water = [
                    i
                    for i in self.scan.recipes[recipe_id]["inputs"]
                    if i["ref"] == "minecraft:water"
                ]
                self.assertEqual(
                    [(i["kind"], i["count"]) for i in water], [("fluid", count)]
                )
        existing = self.scan.recipes["testmod:insolator_existing_fluid"]["inputs"]
        self.assertIn(
            ("fluid", "testmod:water", 125),
            {(i["kind"], i["ref"], i["count"]) for i in existing},
        )
        self.assertNotIn("minecraft:water", {i["ref"] for i in existing})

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

    def test_tconstruct_root_fluid_list_takes_first(self):
        rec = self.scan.recipes["testmod:list_fluid"]
        self.assertIn(
            ("fluid_tag", "testmod:molten", 250),
            {(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]},
        )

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

    def test_fluid_output_amount(self):
        rec = self.scan.recipes["testmod:fluid_out"]
        out = rec["outputs"][0]
        self.assertEqual(
            (out["kind"], out["ref"], out["count_min"]),
            ("fluid", "testmod:molten_iron", 1000),
        )

    def test_fluid_tag_input(self):
        rec = self.scan.recipes["testmod:fluid_tag_in"]
        tags = [i for i in rec["inputs"] if i["kind"] == "fluid_tag"]
        self.assertEqual([(i["ref"], i["count"]) for i in tags], [("testmod:fluids", 500)])

    def test_fluid_amount_tag_input(self):
        rec = self.scan.recipes["testmod:fluid_amount_tag"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]],
            [("fluid_tag", "testmod:fluids", 125)],
        )

    def test_fluid_named_input(self):
        rec = self.scan.recipes["testmod:fluid_named"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]],
            [("fluid", "testmod:molten_gold", 100)],
        )

    def test_input_fluid_snbt(self):
        rec = self.scan.recipes["testmod:input_fluid_snbt"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]],
            [("fluid", "testmod:latex", 250)],
        )

    def test_root_fluid_output(self):
        rec = self.scan.recipes["testmod:root_fluid_out"]
        out = [o for o in rec["outputs"] if o["kind"] == "fluid"]
        self.assertEqual(
            [(o["ref"], o["count_min"]) for o in out], [("testmod:juice", 250)]
        )

    def test_root_fluid_input(self):
        rec = self.scan.recipes["testmod:root_fluid_in"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]],
            [("fluid_tag", "testmod:fluids", 500)],
        )

    def test_unknown_fluid_amount_is_zero(self):
        rec = self.scan.recipes["testmod:unknown_fluid"]
        out = [o for o in rec["outputs"] if o["kind"] == "fluid"]
        self.assertEqual(
            [(o["ref"], o["count_min"]) for o in out], [("testmod:juice", 0)]
        )

    def test_empty_fluid_skipped(self):
        rec = self.scan.recipes["testmod:empty_fluid"]
        self.assertEqual(rec["inputs"], [])

    def test_fermenter_fluid_is_output(self):
        rec = self.scan.recipes["testmod:fermenter"]
        self.assertEqual([i["ref"] for i in rec["inputs"]], ["minecraft:iron_ingot"])
        outs = {(o["kind"], o["ref"], o["count_min"]) for o in rec["outputs"]}
        self.assertIn(("fluid", "testmod:ethanol", 80), outs)
        self.assertIn(("item", "testmod:gear", 1), outs)

    def test_explicit_fluid_input_output(self):
        rec = self.scan.recipes["testmod:explicit_fluid_io"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]],
            [("fluid", "testmod:water", 250)],
        )
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in rec["outputs"]],
            [("fluid", "testmod:steam", 100)],
        )

    def test_common_fluid_stack_shapes(self):
        create = self.scan.recipes["testmod:create_filling"]
        self.assertIn(
            ("fluid_tag", "testmod:fluids", 250),
            {(i["kind"], i["ref"], i["count"]) for i in create["inputs"]},
        )
        thermal = self.scan.recipes["testmod:thermal_fluid_tag"]
        self.assertIn(
            ("fluid_tag", "testmod:fluids", 200),
            {(i["kind"], i["ref"], i["count"]) for i in thermal["inputs"]},
        )
        alloy = self.scan.recipes["testmod:tconstruct_name"]
        self.assertIn(
            ("fluid", "testmod:molten_gold", 90),
            {(i["kind"], i["ref"], i["count"]) for i in alloy["inputs"]},
        )
        self.assertEqual(alloy["outputs"][0]["ref"], "testmod:molten_brass")
        cyclic = self.scan.recipes["testmod:cyclic_mix"]
        self.assertIn(
            ("fluid_tag", "testmod:molten", 1000),
            {(i["kind"], i["ref"], i["count"]) for i in cyclic["inputs"]},
        )

    def test_explicit_fluid_id_wins_over_fluid_tag(self):
        rec = self.scan.recipes["testmod:cyclic_priority"]
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in rec["outputs"]],
            [("fluid", "testmod:water", 1000)],
        )

    def test_numbered_fluid_inputs(self):
        rec = self.scan.recipes["testmod:ie_refinery"]
        refs = {(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]}
        self.assertIn(("fluid_tag", "testmod:fluids", 8), refs)
        self.assertIn(("fluid", "testmod:water", 8), refs)

    def test_pnc_and_amadron_stacks(self):
        thermo = self.scan.recipes["testmod:pnc_thermo"]
        self.assertIn(
            ("item", "minecraft:coal", 1),
            {(i["kind"], i["ref"], i["count"]) for i in thermo["inputs"]},
        )
        self.assertEqual(thermo["outputs"][0]["count_min"], 1000)
        sell = self.scan.recipes["testmod:amadron_sell"]
        self.assertEqual(sell["inputs"][0]["count"], 5)
        self.assertEqual(
            (sell["outputs"][0]["kind"], sell["outputs"][0]["count_min"]),
            ("fluid", 1000),
        )
        buy = self.scan.recipes["testmod:amadron_buy"]
        self.assertEqual(buy["inputs"][0]["kind"], "fluid")
        self.assertEqual(buy["inputs"][0]["count"], 5000)
        self.assertEqual(buy["outputs"][0]["count_min"], 2)

    def test_iep_fluid_fields_and_secondary_result(self):
        rec = self.scan.recipes["testmod:iep_coker"]
        self.assertIn(
            ("fluid_tag", "testmod:fluids", 125),
            {(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]},
        )
        outputs = {(o["kind"], o["ref"]): o for o in rec["outputs"]}
        self.assertEqual(outputs[("fluid", "testmod:diesel")]["count_min"], 27)
        self.assertAlmostEqual(outputs[("item", "testmod:thing")]["chance"], 0.05)
        hydrotreater = self.scan.recipes["testmod:iep_hydrotreater"]
        self.assertIn(
            ("fluid_tag", "testmod:fluids", 5),
            {(i["kind"], i["ref"], i["count"]) for i in hydrotreater["inputs"]},
        )

    def test_snbt_and_dict_fluid_outputs(self):
        dissolution = self.scan.recipes["testmod:dissolution_fluid"]
        self.assertIn(
            ("fluid", "testmod:steam", 150),
            {(o["kind"], o["ref"], o["count_min"]) for o in dissolution["outputs"]},
        )
        fermentation = self.scan.recipes["testmod:fermentation_fluid"]
        self.assertIn(
            ("fluid", "testmod:tea", 500),
            {(o["kind"], o["ref"], o["count_min"]) for o in fermentation["outputs"]},
        )
        self.assertNotIn("minecraft:empty", {i["ref"] for i in fermentation["inputs"]})
        extractor = self.scan.recipes["testmod:if_fluid_extractor"]
        self.assertIn(
            ("fluid", "testmod:latex", 4),
            {(o["kind"], o["ref"], o["count_min"]) for o in extractor["outputs"]},
        )

    def test_non_recipe_tables_are_skipped(self):
        self.assertNotIn("testmod:material_table", self.scan.recipes)
        self.assertNotIn("testmod:coe_extracting", self.scan.recipes)
        self.assertNotIn("testmod:thermal_fuel", self.scan.recipes)

    def test_ad_astra_ratio_conversion(self):
        rec = self.scan.recipes["testmod:ad_astra_ratio"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]],
            [("fluid", "minecraft:water", 0)],
        )
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in rec["outputs"]],
            [("fluid", "testmod:oxygen", 0)],
        )
        self.assertIn('"conversion_ratio": 0.05', rec["raw_json"])
        text = recipe_query.search(self.db, "testmod:oxygen", "howto")
        for expected in (
            "比例转化",
            "ratio=0.05",
            "每 20 mB",
            "向下取整",
            "参考 1000 mB → 50 mB",
        ):
            self.assertIn(expected, text)

    def test_ad_astra_conversion_variants(self):
        fuel = self.scan.recipes["testmod:ad_astra_fuel_ratio"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in fuel["inputs"]],
            [("fluid_tag", "testmod:fluids", 0)],
        )
        self.assertEqual(len(fuel["outputs"]), 1)
        fuel_text = recipe_query.search(self.db, "testmod:fuel", "howto")
        self.assertIn("ratio=1", fuel_text)
        self.assertIn("参考 1000 mB → 1000 mB", fuel_text)
        uses = recipe_query.search(self.db, "testmod:water", "uses", limit=20)
        self.assertIn("ad_astra:fuel_conversion", uses)

        cryo = self.scan.recipes["testmod:ad_astra_cryo_ratio"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in cryo["inputs"]],
            [("item", "testmod:ice_shard", 1)],
        )
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in cryo["outputs"]],
            [("fluid", "testmod:cryo_fuel", 0)],
        )
        cryo_text = recipe_query.search(self.db, "testmod:ice_shard", "uses")
        self.assertIn("每个物品产出 25 mB", cryo_text)

        tagged = self.scan.recipes["testmod:ad_astra_cryo_tag"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in tagged["inputs"]],
            [("tag", "testmod:ice", 1)],
        )

    def test_ad_astra_millibuckets(self):
        refining = self.scan.recipes["testmod:ad_astra_refining"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in refining["inputs"]],
            [("fluid_tag", "testmod:fluids", 5)],
        )
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in refining["outputs"]],
            [("fluid", "testmod:refined_fuel", 5)],
        )
        text = recipe_query.search(self.db, "testmod:refined_fuel", "howto")
        self.assertIn("5 mB", text)
        self.assertNotIn("比例转化", text)
        self.assertNotIn("ratio", text)

        freezing = self.scan.recipes["testmod:ad_astra_cryo_freezing"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in freezing["inputs"]],
            [("item", "testmod:ice_shard", 1)],
        )
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in freezing["outputs"]],
            [("fluid", "testmod:frozen_fuel", 1)],
        )
        text = recipe_query.search(self.db, "testmod:frozen_fuel", "howto")
        self.assertIn("1 mB", text)
        self.assertNotIn("比例转化", text)
        self.assertNotIn("ratio", text)

    def test_ae2_entropy_drops(self):
        rec = self.scan.recipes["testmod:ae2_entropy_snowball"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in rec["inputs"]],
            [("fluid", "minecraft:flowing_water", 0)],
        )
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in rec["outputs"]],
            [("item", "minecraft:snowball", 1)],
        )
        self.assertIn('"mode": "cool"', rec["raw_json"])
        text = recipe_query.search(self.db, "minecraft:snowball", "howto")
        self.assertIn("ae2:entropy", text)
        self.assertIn("冷却", text)
        self.assertIn("相变", text)
        self.assertIn("数量未知", text)
        for unwanted in (" 0 mB", "1000 mB", "×0"):
            self.assertNotIn(unwanted, text)

    def test_ae2_entropy_blocks_fluids_and_states(self):
        entropy = [
            rec
            for rec in self.scan.recipes.values()
            if rec["recipe_type"] == "ae2:entropy"
        ]
        self.assertEqual(len(entropy), 11)
        self.assertTrue(all(rec["parsed"] == 1 for rec in entropy))

        grass = self.scan.recipes["testmod:ae2_entropy_grass"]
        self.assertEqual(
            [(i["kind"], i["ref"], i["count"]) for i in grass["inputs"]],
            [("block", "minecraft:grass_block", 0)],
        )
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in grass["outputs"]],
            [("block", "minecraft:dirt", 0)],
        )
        text = recipe_query.search(self.db, "minecraft:dirt", "howto")
        self.assertIn("泥土（方块）", text)
        self.assertNotIn("×0", text)

        air = self.scan.recipes["testmod:ae2_entropy_air"]
        self.assertEqual(air["outputs"][0]["ref"], "minecraft:air")
        ice_water = self.scan.recipes["testmod:ae2_entropy_ice_water"]
        self.assertEqual(len(ice_water["outputs"]), 1)
        self.assertEqual(ice_water["outputs"][0]["kind"], "fluid")
        text = recipe_query.search(self.db, "minecraft:flowing_water", "howto")
        self.assertIn("加热相变", text)
        self.assertNotIn(" 0 mB", text)
        self.assertNotIn("1000 mB", text)

        states = self.scan.recipes["testmod:ae2_entropy_states"]
        self.assertEqual(
            {(i["kind"], i["ref"], i["count"]) for i in states["inputs"]},
            {
                ("block", "testmod:entropy_input", 0),
                ("fluid", "testmod:water", 0),
            },
        )
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in states["outputs"]],
            [
                ("block", "testmod:entropy_block", 0),
                ("item", "testmod:entropy_drop", 2),
            ],
        )
        text = recipe_query.search(self.db, "testmod:entropy_drop", "howto")
        self.assertIn("相变输出方块（方块）", text)
        self.assertIn("相变掉落物 ×2", text)
        self.assertIn("含状态约束，以 JEI 为准", text)
        self.assertNotIn("testmod:steam", text)
        self.assertNotIn("×0", text)
        block_uses = recipe_query.search(self.db, "testmod:entropy_input", "uses")
        self.assertIn("相变输出方块", block_uses)

    def test_fluid_and_gas_tags_are_independent(self):
        self.assertIn(("testmod:fluids", "testmod:water"), self.scan.fluid_tags)
        self.assertNotIn(("testmod:fluids", "testmod:gear"), self.scan.fluid_tags)
        self.assertIn(("testmod:fluids", "testmod:gear"), self.scan.item_tags)
        self.assertIn(
            ("mekanism:deuterium", "mekanismgenerators:deuterium"),
            self.scan.gas_tags,
        )
        self.assertNotIn(
            ("mekanism:deuterium", "testmod:not_a_gas"), self.scan.gas_tags
        )

    def test_mekanism_reaction_slots_and_narrow_amount(self):
        rec = self.scan.recipes["testmod:mek_reaction"]
        inputs = {(i["kind"], i["ref"]): i["count"] for i in rec["inputs"]}
        self.assertEqual(inputs[("tag", "testmod:ingots")], 8)
        self.assertEqual(inputs[("fluid_tag", "testmod:fluids")], 25)
        self.assertEqual(inputs[("gas", "testmod:oxygen")], 25)
        outputs = {(o["kind"], o["ref"]) for o in rec["outputs"]}
        self.assertIn(("gas", "testmod:hydrogen"), outputs)
        self.assertIn(("item", "testmod:gear"), outputs)
        sawing = self.scan.recipes["testmod:mek_sawing_amount"]
        self.assertEqual(sawing["inputs"][0]["count"], 1)

    def test_mekanism_washing_slurry(self):
        rec = self.scan.recipes["testmod:mek_washing"]
        inputs = {(i["kind"], i["ref"]): i["count"] for i in rec["inputs"]}
        self.assertEqual(inputs[("fluid_tag", "testmod:fluids")], 5)
        self.assertEqual(inputs[("slurry", "testmod:dirty_copper")], 1)
        self.assertEqual(
            [(o["kind"], o["ref"], o["count_min"]) for o in rec["outputs"]],
            [("slurry", "testmod:clean_copper", 1)],
        )

    def test_rotary_splits_directions(self):
        forward = self.scan.recipes["testmod:rotary#1"]
        self.assertEqual(forward["inputs"][0]["kind"], "fluid_tag")
        self.assertEqual(
            [(o["kind"], o["ref"]) for o in forward["outputs"]],
            [("gas", "testmod:steam_gas")],
        )
        reverse = self.scan.recipes["testmod:rotary#2"]
        self.assertEqual(reverse["inputs"][0]["kind"], "gas")
        self.assertEqual(
            [(o["kind"], o["ref"]) for o in reverse["outputs"]],
            [("fluid", "testmod:water")],
        )
        self.assertEqual(self.scan.multi_leaf["testmod:rotary"], 2)

    def test_rotary_gas_tag_and_override_cleanup(self):
        reverse = self.scan.recipes["testmod:rotary_gas_tag#2"]
        self.assertEqual(reverse["inputs"][0]["kind"], "gas_tag")
        self.assertEqual(reverse["inputs"][0]["ref"], "mekanism:deuterium")
        self.assertEqual(
            reverse["outputs"][0]["ref"], "mekanismgenerators:deuterium"
        )
        for recipe_id in ("testmod:rotary_disabled", "testmod:rotary_empty"):
            self.assertNotIn(recipe_id + "#1", self.scan.recipes)
            self.assertNotIn(recipe_id + "#2", self.scan.recipes)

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
        store.write_recipes(
            self.db,
            list(scan.recipes.values()),
            scan.item_tags,
            scan.fluid_tags,
            scan.gas_tags,
        )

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

    def _recipe_line(self, recipe_id):
        rows = recipe_query._uses(self.db, "minecraft:iron_ingot")
        row = [r for r in rows if r["recipe_id"] == recipe_id][0]
        detail = recipe_query._details(self.db, [row["id"]])[row["id"]]
        names = recipe_query._names(
            self.db,
            [i["ref"] for i in detail["inputs"]]
            + [o["ref"] for o in detail["outputs"]],
        )
        return recipe_query._format_recipe(self.db, row, detail, names, {})

    def test_fluid_display_mb(self):
        line = self._recipe_line("testmod:fluid_out")
        self.assertIn("1000 mB", line)
        self.assertIn("（流体）", line)

    def test_fluid_tag_display(self):
        line = self._recipe_line("testmod:list_cast")
        self.assertIn("（流体标签）", line)
        self.assertIn("500 mB", line)

    def test_fluid_unknown_display(self):
        line = self._recipe_line("testmod:unknown_fluid")
        self.assertIn("数量未知", line)

    def test_fluid_howto_and_uses(self):
        howto = recipe_query.search(self.db, "testmod:steam", "howto", limit=20)
        self.assertIn("测试蒸汽（流体） 100 mB", howto)
        self.assertIn("测试蒸汽（流体） 150 mB", howto)
        uses = recipe_query.search(self.db, "测试水", "uses", limit=20)
        self.assertIn("250 mB", uses)
        self.assertIn("#testmod:fluids（流体标签） 200 mB", uses)
        self.assertIn("测试水（流体） 8 mB", uses)

    def test_generic_snbt_fluid_output_query(self):
        text = recipe_query.search(self.db, "testmod:latex", "howto")
        self.assertIn("testmod:latex（流体） 4 mB", text)
        self.assertNotIn("{Amount:4", text)

    def test_pnc_and_amadron_query_text(self):
        thermo = recipe_query.search(self.db, "测试塑料", "howto")
        self.assertIn("minecraft:coal ×1", thermo)
        self.assertIn("1000 mB", thermo)
        self.assertIn("压力/温度", thermo)
        lubricant = recipe_query.search(self.db, "testmod:lubricant", "howto")
        self.assertIn("minecraft:emerald ×5", lubricant)
        self.assertIn("1000 mB", lubricant)

    def test_iep_secondary_chance_query_text(self):
        text = recipe_query.search(self.db, "testmod:diesel", "howto")
        self.assertIn("27 mB", text)
        self.assertIn("（5%）", text)

    def test_thermal_guaranteed_and_bonus_query_text(self):
        expected = {
            "testmod:thermal_fractional": "保底分数产物 ×4，50% 概率追加 ×1",
            "testmod:thermal_count": "保底多份产物 ×8，50% 概率追加 ×2",
            "testmod:thermal_integer": "保底整数产物 ×6",
            "testmod:thermal_regular": "普通概率产物 ×1（50%）",
        }
        for item_id, text in expected.items():
            with self.subTest(item_id=item_id):
                result = recipe_query.search(self.db, item_id, "howto")
                self.assertIn(text, result)
                self.assertNotIn("450%", result)
                if item_id == "testmod:thermal_integer":
                    self.assertNotIn("0% 概率追加", result)

    def test_insolator_water_query_and_uses(self):
        expected = {
            "testmod:insolator_default": "水（流体） 500 mB",
            "testmod:insolator_mod": "水（流体） 250 mB",
            "testmod:insolator_explicit": "水（流体） 50 mB",
        }
        for item_id, text in expected.items():
            with self.subTest(item_id=item_id):
                self.assertIn(text, recipe_query.search(self.db, item_id, "howto"))
        existing = recipe_query.search(
            self.db, "testmod:insolator_existing_fluid", "howto"
        )
        self.assertIn("测试水（流体） 125 mB", existing)
        self.assertNotIn("水（流体） 1000 mB", existing)
        uses = recipe_query.search(self.db, "minecraft:water", "uses", limit=20)
        for name in ("默认水产物", "显式水产物"):
            self.assertIn(name, uses)
        self.assertNotIn("已有流体产物", uses)

    def test_mekanism_reaction_query(self):
        text = recipe_query.search(self.db, "testmod:gear", "howto", limit=20)
        self.assertIn("testmod:oxygen（气体） 25 mB", text)
        self.assertIn("testmod:hydrogen（气体） 25 mB", text)
        self.assertIn("#testmod:ingots", text)
        self.assertIn("×8", text)

    def test_mekanism_washing_query(self):
        text = recipe_query.search(self.db, "testmod:clean_copper", "howto")
        self.assertIn("testmod:dirty_copper（泥浆） 1 mB", text)
        self.assertIn("#testmod:fluids（流体标签） 5 mB", text)
        self.assertIn("testmod:clean_copper（泥浆） 1 mB", text)

    def test_rotary_query_directions(self):
        howto = recipe_query.search(self.db, "testmod:water", "howto")
        self.assertIn("testmod:steam_gas（气体） 1 mB", howto)
        self.assertNotIn("流体标签", howto)
        uses = recipe_query.search(self.db, "testmod:steam_gas", "uses")
        self.assertIn("测试水（流体） 1 mB", uses)
        self.assertNotIn("流体标签", uses)
        tagged = recipe_query.search(
            self.db, "mekanismgenerators:deuterium", "uses"
        )
        self.assertIn("#mekanism:deuterium（气体标签） 1 mB", tagged)
        self.assertIn("mekanismgenerators:deuterium（流体） 1 mB", tagged)

    def test_item_and_fluid_tags_do_not_cross_match(self):
        rows = recipe_query._uses(self.db, "testmod:gear")
        self.assertNotIn(
            "testmod:root_fluid_in", {row["recipe_id"] for row in rows}
        )

    def test_old_schema_requires_rebuild(self):
        old_db = os.path.join(self.root, "old.db")
        with store._connect(old_db) as conn:
            conn.executescript(
                """
                CREATE TABLE recipe (
                  id INTEGER PRIMARY KEY, recipe_id TEXT, recipe_type TEXT,
                  time_ticks INTEGER, xp REAL, conditional TEXT, parsed INTEGER
                );
                CREATE TABLE recipe_output (recipe_pk INTEGER, kind TEXT, ref TEXT);
                CREATE TABLE recipe_input (recipe_pk INTEGER, kind TEXT, ref TEXT);
                CREATE TABLE item_tag (tag TEXT, item_id TEXT);
                """
            )
        text = recipe_query.search(old_db, "testmod:water", "uses")
        self.assertIn("尚未构建或版本过旧", text)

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
                    "fluid_tags": 2,
                    "gas_tags": 1,
                    "unparsed": 1,
                    "dead": 2,
                },
            }
        )
        self.assertIn("配方：10 条 / 3 种类型", text)
        self.assertIn("标签：物品 4 / 流体 2 / 气体 1", text)


if __name__ == "__main__":
    unittest.main()
