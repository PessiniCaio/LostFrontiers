#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT
FEATURES_DIR = BP / "features"
RULES_DIR = BP / "feature_rules"
CONFIG_PATH = BP / "config" / "worldgen_config.json"

RULE_FILE_MAP = {
    "micro_shrine": "micro_shrine_feature_rule.json",
    "micro_camp": "micro_camp_feature_rule.json",
    "micro_relic": "micro_relic_feature_rule.json",
    "trail": "trail_network_feature_rule.json",
    "underground_poi": "underground_poi_feature_rule.json",
}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: dict):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def biome_filter_from_config(include_tags: list[str], exclude_tags: list[str]):
    filters = [
        {"test": "has_biome_tag", "operator": "==", "value": tag}
        for tag in include_tags
    ]
    if exclude_tags:
        filters.append(
            {
                "all_of": [
                    {"test": "has_biome_tag", "operator": "!=", "value": tag}
                    for tag in exclude_tags
                ]
            }
        )
    return filters


def update_feature_rules(config: dict, profile: dict):
    surface = config["distribution"]["surface"]
    underground = config["distribution"]["underground"]
    biome_rules = config["biome_rules"]
    iterations = profile["iterations"]

    for rule_key, file_name in RULE_FILE_MAP.items():
        path = RULES_DIR / file_name
        doc = read_json(path)
        body = doc["minecraft:feature_rules"]

        body["conditions"]["minecraft:biome_filter"] = biome_filter_from_config(
            biome_rules[rule_key]["include_tags"],
            biome_rules[rule_key]["exclude_tags"],
        )

        if rule_key == "underground_poi":
            body["distribution"] = {
                "iterations": int(iterations[rule_key]),
                "x": int(underground["x"]),
                "y": int(underground["y"]),
                "z": int(underground["z"]),
            }
        else:
            body["distribution"] = {
                "iterations": int(iterations[rule_key]),
                "coordinate_eval_order": surface["coordinate_eval_order"],
                "x": {
                    "distribution": "uniform",
                    "extent": [int(surface["x_extent"][0]), int(surface["x_extent"][1])],
                },
                "y": surface["y_expression"],
                "z": {
                    "distribution": "uniform",
                    "extent": [int(surface["z_extent"][0]), int(surface["z_extent"][1])],
                },
            }

        write_json(path, doc)


def find_feature_path(feature_id: str):
    suffix = feature_id.split(":", 1)[1]
    return FEATURES_DIR / f"{suffix}.json"


def update_rare_features(config: dict, profile: dict):
    rare_weights = profile["rare_feature_weights"]
    mapping = config["rare_feature_mapping"]

    for rare_feature_id, refs in mapping.items():
        path = find_feature_path(rare_feature_id)
        doc = read_json(path)
        body = doc["minecraft:weighted_random_feature"]
        weights = rare_weights[rare_feature_id]
        body["features"] = [
            [refs["place_feature"], int(weights["place_weight"])],
            [refs["noop_feature"], int(weights["noop_weight"])],
        ]
        write_json(path, doc)


def effective_selector_weights(config: dict, profile: dict):
    merged = {
        feature_id: [[row[0], int(row[1])] for row in rows]
        for feature_id, rows in config["selector_feature_weights"].items()
    }
    for feature_id, rows in profile.get("selector_feature_weights_override", {}).items():
        merged[feature_id] = [[row[0], int(row[1])] for row in rows]
    return merged


def update_selector_features(config: dict, profile: dict):
    selector_cfg = effective_selector_weights(config, profile)
    for feature_id, rows in selector_cfg.items():
        path = find_feature_path(feature_id)
        doc = read_json(path)
        body = doc["minecraft:weighted_random_feature"]
        body["features"] = rows
        write_json(path, doc)


def update_structure_template_features(config: dict):
    defaults = config["structure_template_defaults"]
    overrides = config["structure_template_overrides"]
    files = FEATURES_DIR.glob("*_structure_feature.json")

    for path in files:
        doc = read_json(path)
        body = doc.get("minecraft:structure_template_feature")
        if not body:
            continue
        identifier = body["description"]["identifier"]
        merged = dict(defaults)
        merged.update(overrides.get(identifier, {}))
        body["adjustment_radius"] = int(merged["adjustment_radius"])
        body["facing_direction"] = merged["facing_direction"]
        if merged.get("grounded", True):
            body["constraints"] = {"grounded": {}}
        else:
            body.pop("constraints", None)
        write_json(path, doc)


def update_snap_features(config: dict):
    snap_cfg = config["snap_features"]
    for feature_id, data in snap_cfg.items():
        path = find_feature_path(feature_id)
        doc = read_json(path)
        body = doc.get("minecraft:snap_to_surface_feature")
        if not body:
            continue
        body["vertical_search_range"] = int(data["vertical_search_range"])
        body["surface"] = data["surface"]
        write_json(path, doc)


def validate_config(config: dict, profile_name: str):
    if profile_name not in config["profiles"]:
        keys = ", ".join(sorted(config["profiles"].keys()))
        raise ValueError(f"Unknown profile '{profile_name}'. Available: {keys}")


def main():
    parser = argparse.ArgumentParser(
        description="Apply Lost Frontiers worldgen config to feature and feature_rule JSON files."
    )
    parser.add_argument(
        "--profile",
        help="Profile override (sparse, balanced, dense). If omitted, active_profile is used.",
    )
    args = parser.parse_args()

    config = read_json(CONFIG_PATH)
    profile_name = args.profile or config["active_profile"]
    validate_config(config, profile_name)
    profile = config["profiles"][profile_name]

    if args.profile:
        config["active_profile"] = profile_name
        write_json(CONFIG_PATH, config)

    update_feature_rules(config, profile)
    update_rare_features(config, profile)
    update_selector_features(config, profile)
    update_structure_template_features(config)
    update_snap_features(config)

    print("=== Lost Frontiers Worldgen Apply ===")
    print(f"Config: {CONFIG_PATH}")
    print(f"Applied profile: {profile_name}")
    if args.profile:
        print(f"Saved active_profile: {profile_name}")
    print("Updated:")
    print("- feature_rules (distribution + biome filters)")
    print("- rare weighted features")
    print("- selector weighted features")
    print("- structure template feature defaults/overrides")
    print("- snap_to_surface feature settings")


if __name__ == "__main__":
    main()
