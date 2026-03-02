#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT
CONFIG_PATH = BP / "config" / "worldgen_config.json"

RULE_FILE_MAP = {
    "micro_shrine": "micro_shrine_feature_rule.json",
    "micro_camp": "micro_camp_feature_rule.json",
    "micro_relic": "micro_relic_feature_rule.json",
    "trail": "trail_network_feature_rule.json",
    "underground_poi": "underground_poi_feature_rule.json",
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def feature_identifier_and_body(doc: dict):
    for key, value in doc.items():
        if key.startswith("minecraft:") and key != "format_version":
            return value["description"]["identifier"], key, value
    return None, None, None


def build_expected_biome_filter(include_tags: list[str], exclude_tags: list[str]):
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


def effective_selector_weights(config: dict, profile: dict):
    merged = {
        feature_id: [[row[0], int(row[1])] for row in rows]
        for feature_id, rows in config["selector_feature_weights"].items()
    }
    for feature_id, rows in profile.get("selector_feature_weights_override", {}).items():
        merged[feature_id] = [[row[0], int(row[1])] for row in rows]
    return merged


def check_worldgen_config_sync(feature_map: dict, errors: list[str], warnings: list[str]):
    if not CONFIG_PATH.exists():
        warnings.append(f"Config not found: {CONFIG_PATH}")
        return

    cfg = load_json(CONFIG_PATH)
    profile_name = cfg.get("active_profile")
    profiles = cfg.get("profiles", {})
    if profile_name not in profiles:
        errors.append(f"worldgen_config active_profile invalid: {profile_name}")
        return

    profile = profiles[profile_name]
    iterations = profile["iterations"]
    rare_weights = profile["rare_feature_weights"]
    selector_weights = effective_selector_weights(cfg, profile)
    rare_mapping = cfg["rare_feature_mapping"]
    biome_rules = cfg["biome_rules"]
    surface_dist = cfg["distribution"]["surface"]
    underground_dist = cfg["distribution"]["underground"]
    snap_cfg = cfg["snap_features"]
    template_defaults = cfg["structure_template_defaults"]
    template_overrides = cfg["structure_template_overrides"]

    for rule_key, file_name in RULE_FILE_MAP.items():
        rp = BP / "feature_rules" / file_name
        doc = load_json(rp)
        rule = doc["minecraft:feature_rules"]
        got_iter = int(rule["distribution"]["iterations"])
        exp_iter = int(iterations[rule_key])
        if got_iter != exp_iter:
            errors.append(f"{rule['description']['identifier']}: iterations {got_iter} != config {exp_iter}")

        got_biomes = rule["conditions"].get("minecraft:biome_filter", [])
        exp_biomes = build_expected_biome_filter(
            biome_rules[rule_key]["include_tags"],
            biome_rules[rule_key]["exclude_tags"],
        )
        if got_biomes != exp_biomes:
            errors.append(f"{rule['description']['identifier']}: biome_filter is not in sync with worldgen_config")

        if rule_key == "underground_poi":
            for axis in ("x", "y", "z"):
                if int(rule["distribution"][axis]) != int(underground_dist[axis]):
                    errors.append(
                        f"{rule['description']['identifier']}: distribution.{axis} "
                        f"{rule['distribution'][axis]} != config {underground_dist[axis]}"
                    )
        else:
            dist = rule["distribution"]
            if dist.get("coordinate_eval_order") != surface_dist["coordinate_eval_order"]:
                errors.append(
                    f"{rule['description']['identifier']}: coordinate_eval_order mismatch "
                    f"({dist.get('coordinate_eval_order')} != {surface_dist['coordinate_eval_order']})"
                )
            if dist.get("y") != surface_dist["y_expression"]:
                errors.append(f"{rule['description']['identifier']}: y expression mismatch with worldgen_config")
            if dist.get("x", {}).get("extent") != surface_dist["x_extent"]:
                errors.append(f"{rule['description']['identifier']}: x extent mismatch with worldgen_config")
            if dist.get("z", {}).get("extent") != surface_dist["z_extent"]:
                errors.append(f"{rule['description']['identifier']}: z extent mismatch with worldgen_config")

    for feature_id, refs in rare_mapping.items():
        body = feature_map[feature_id]["body"]
        got_rows = body["features"]
        exp = rare_weights[feature_id]
        exp_rows = [
            [refs["place_feature"], int(exp["place_weight"])],
            [refs["noop_feature"], int(exp["noop_weight"])],
        ]
        if got_rows != exp_rows:
            errors.append(f"{feature_id}: rare feature weights out of sync with worldgen_config")

    for feature_id, rows in selector_weights.items():
        body = feature_map[feature_id]["body"]
        got_rows = body["features"]
        if got_rows != rows:
            errors.append(f"{feature_id}: selector weights out of sync with worldgen_config")

    for feature_id, snap_data in snap_cfg.items():
        body = feature_map.get(feature_id, {}).get("body")
        if not body:
            errors.append(f"{feature_id}: snap feature missing")
            continue
        got_range = int(body["vertical_search_range"])
        got_surface = body["surface"]
        if got_range != int(snap_data["vertical_search_range"]) or got_surface != snap_data["surface"]:
            errors.append(f"{feature_id}: snap settings out of sync with worldgen_config")

    for fid, meta in feature_map.items():
        body = meta["body"]
        if "structure_name" not in body:
            continue
        merged = dict(template_defaults)
        merged.update(template_overrides.get(fid, {}))
        got_radius = int(body.get("adjustment_radius", -1))
        got_facing = body.get("facing_direction")
        has_grounded = "constraints" in body and "grounded" in body["constraints"]
        if got_radius != int(merged["adjustment_radius"]):
            errors.append(f"{fid}: adjustment_radius out of sync with worldgen_config")
        if got_facing != merged["facing_direction"]:
            errors.append(f"{fid}: facing_direction out of sync with worldgen_config")
        if bool(merged.get("grounded", True)) != bool(has_grounded):
            errors.append(f"{fid}: grounded constraint out of sync with worldgen_config")

    warnings.append(f"Worldgen config: active_profile={profile_name}")


def main():
    feature_files = sorted((BP / "features").glob("*.json"))
    feature_map = {}
    errors = []
    warnings = []

    for fp in feature_files:
        try:
            doc = load_json(fp)
        except Exception as exc:
            errors.append(f"Invalid JSON in {fp}: {exc}")
            continue
        fid, ftype, body = feature_identifier_and_body(doc)
        if not fid:
            errors.append(f"Feature without identifier in {fp}")
            continue
        feature_map[fid] = {"file": fp, "type": ftype, "body": body}

    for fid, meta in feature_map.items():
        body = meta["body"]
        if "structure_name" in body:
            sid = body["structure_name"]
            if ":" not in sid:
                errors.append(f"{fid}: invalid structure_name: {sid}")
            else:
                ns, name = sid.split(":", 1)
                sp = BP / "structures" / ns / f"{name}.mcstructure"
                if not sp.exists():
                    errors.append(f"{fid}: missing structure file: {sp}")

        if "features" in body:
            for row in body["features"]:
                ref = row[0] if isinstance(row, list) else row
                if ref not in feature_map:
                    errors.append(f"{fid}: missing nested feature ref -> {ref}")

        if "places_feature" in body:
            ref = body["places_feature"]
            if ref not in feature_map:
                errors.append(f"{fid}: missing places_feature ref -> {ref}")

        if "feature_to_snap" in body:
            ref = body["feature_to_snap"]
            if ref not in feature_map:
                errors.append(f"{fid}: missing feature_to_snap ref -> {ref}")

    for rp in sorted((BP / "feature_rules").glob("*.json")):
        doc = load_json(rp)
        rules = doc.get("minecraft:feature_rules", {})
        desc = rules.get("description", {})
        rid = desc.get("identifier", rp.stem)
        pf = desc.get("places_feature")
        if pf and pf not in feature_map:
            errors.append(f"{rid}: missing places_feature ref -> {pf}")

    check_worldgen_config_sync(feature_map, errors, warnings)

    print("=== Lost Frontiers Pack Verify ===")
    print(f"Features: {len(feature_map)}")
    print(f"Feature rules: {len(list((BP / 'feature_rules').glob('*.json')))}")
    print(f"Structures: {len(list((BP / 'structures').rglob('*.mcstructure')))}")
    for warning in warnings:
        print(f"WARN: {warning}")

    print("\nRare features (noop ratio):")
    for fid, meta in sorted(feature_map.items()):
        body = meta["body"]
        if "features" not in body:
            continue
        refs = body["features"]
        noops = [r for r in refs if isinstance(r, list) and "noop" in r[0]]
        if noops:
            total = sum(int(r[1]) for r in refs if isinstance(r, list) and len(r) > 1)
            noop_w = sum(int(r[1]) for r in noops)
            print(f"- {fid}: noop {noop_w}/{total} ({(noop_w/total)*100:.1f}%)")

    if errors:
        print("\nERRORS:")
        for err in errors:
            print(f"- {err}")
        raise SystemExit(1)

    print("\nOK: references and worldgen config are in sync.")


if __name__ == "__main__":
    main()
