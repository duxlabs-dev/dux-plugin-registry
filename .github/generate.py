#!/usr/bin/env python3
"""Generate README.md from the plugin folders and themes/*.json using README_TEMPLATE.md."""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

import check_wcag
from apps import APPS, PLUGIN_DIRS, REPO_ROOT

CAMEL_CASE_PATTERN = re.compile(r"^[a-z][a-zA-Z0-9]*$")
REQUIRES_APP_PATTERN = re.compile(r">=\d+\.\d+\.\d+", re.ASCII)
# The id names the install folder, so no dots or separators.
PLUGIN_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*", re.ASCII)
THEME_REQUIRED_FIELDS = [
    "id",
    "name",
    "version",
    "author",
    "description",
    "dark",
    "light",
]


def load_plugins(plugins_dir: Path) -> list[dict]:
    plugins = []

    for json_file in plugins_dir.glob("*.json"):
        try:
            with open(json_file) as f:
                plugins.append(json.load(f))
        except json.JSONDecodeError as e:
            print(f"Error parsing {json_file}: {e}", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"Error reading {json_file}: {e}", file=sys.stderr)
            sys.exit(1)

    return sorted(plugins, key=lambda p: p.get("name", ""))


def validate_plugin(plugin: dict, filename: str) -> bool:
    """Validate required fields in plugin data."""
    required_fields = [
        "id",
        "name",
        "capabilities",
        "category",
        "repo",
        "author",
        "description",
        "dependencies",
        "compositors",
        "distro",
    ]

    missing_fields = [field for field in required_fields if field not in plugin]

    if missing_fields:
        print(
            f"Validation error in {filename}: Missing required fields: {', '.join(missing_fields)}",
            file=sys.stderr,
        )
        return False

    if not isinstance(plugin["id"], str) or not PLUGIN_ID_PATTERN.fullmatch(plugin["id"]):
        print(
            f"Validation error in {filename}: 'id' may only use letters, digits, '-' and '_'",
            file=sys.stderr,
        )
        return False

    for field in ("capabilities", "dependencies"):
        value = plugin[field]
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            continue
        print(
            f"Validation error in {filename}: '{field}' must be a list of strings",
            file=sys.stderr,
        )
        return False

    if "i18n" in plugin and not isinstance(plugin["i18n"], bool):
        print(
            f"Validation error in {filename}: 'i18n' must be a boolean",
            file=sys.stderr,
        )
        return False

    for field in (app["requires"] for app in APPS):
        requires = plugin.get(field)
        if requires is None:
            continue
        if isinstance(requires, str) and REQUIRES_APP_PATTERN.fullmatch(requires):
            continue
        print(
            f"Validation error in {filename}: '{field}' must look like '>=1.2.3'",
            file=sys.stderr,
        )
        return False

    return True


def validate_app_entry(plugin: dict, json_file: Path) -> bool:
    """The folder decides the app: an entry carries its own folder's capability and no other's."""
    capabilities = plugin.get("capabilities", [])
    errors = []

    for app in APPS:
        capability = app["capability"]
        in_folder = REPO_ROOT / app["dir"] == json_file.parent
        if in_folder and capability not in capabilities:
            errors.append(f"entries in {app['dir']}/ must list the capability '{capability}'")
        if not in_folder and capability in capabilities:
            errors.append(f"capability '{capability}' is only for entries in {app['dir']}/")
        if not in_folder:
            continue
        if "requires_dms" in plugin:
            errors.append(f"entries in {app['dir']}/ use '{app['requires']}', not 'requires_dms'")
        if app["dependency"] not in plugin.get("dependencies", []):
            errors.append(f"entries in {app['dir']}/ must list '{app['dependency']}' in dependencies")

    for error in errors:
        print(f"Validation error in {json_file.name}: {error}", file=sys.stderr)
    return not errors


def validate_all_plugins() -> bool:
    all_valid = True

    for folder in sorted(set(REPO_ROOT.glob("*/plugins")) - set(PLUGIN_DIRS)):
        print(
            f"{folder.relative_to(REPO_ROOT)}/ is not a known app folder, add it to .github/apps.py",
            file=sys.stderr,
        )
        all_valid = False
    seen_ids = {}
    seen_names = {}

    for json_file in (f for d in PLUGIN_DIRS for f in d.glob("*.json")):
        try:
            with open(json_file) as f:
                plugin_data = json.load(f)
                if not validate_plugin(plugin_data, json_file.name):
                    all_valid = False
                if not validate_app_entry(plugin_data, json_file):
                    all_valid = False

                plugin_id = plugin_data.get("id")
                if plugin_id:
                    if plugin_id in seen_ids:
                        print(
                            f"Duplicate ID '{plugin_id}' found in {json_file.name} "
                            f"(previously in {seen_ids[plugin_id].name})",
                            file=sys.stderr,
                        )
                        all_valid = False
                    else:
                        seen_ids[plugin_id] = json_file

                plugin_name = plugin_data.get("name")
                if plugin_name:
                    if plugin_name in seen_names:
                        print(
                            f"Duplicate name '{plugin_name}' found in {json_file.name} "
                            f"(previously in {seen_names[plugin_name].name})",
                            file=sys.stderr,
                        )
                        all_valid = False
                    else:
                        seen_names[plugin_name] = json_file

        except json.JSONDecodeError as e:
            print(f"JSON parse error in {json_file}: {e}", file=sys.stderr)
            all_valid = False
        except Exception as e:
            print(f"Error reading {json_file}: {e}", file=sys.stderr)
            all_valid = False

    for value in sorted(seen_ids.keys() & seen_names.keys()):
        if seen_ids[value] == seen_names[value]:
            continue
        print(
            f"ID '{value}' in {seen_ids[value]} is also the name of the plugin in {seen_names[value]}",
            file=sys.stderr,
        )
        all_valid = False

    return all_valid


def validate_theme(theme: dict, filename: str) -> bool:
    """Validate required fields in theme data."""
    missing = [f for f in THEME_REQUIRED_FIELDS if f not in theme]
    if missing:
        print(
            f"Theme validation error in {filename}: Missing fields: {', '.join(missing)}",
            file=sys.stderr,
        )
        return False

    theme_id = theme.get("id", "")
    if not CAMEL_CASE_PATTERN.match(theme_id):
        print(
            f"Theme validation error in {filename}: ID '{theme_id}' must be camelCase",
            file=sys.stderr,
        )
        return False

    return True


def validate_all_themes(themes_dir: Path) -> bool:
    """Validate all theme folders."""
    if not themes_dir.exists():
        return True

    theme_dirs = [
        d for d in themes_dir.iterdir() if d.is_dir() and (d / "theme.json").exists()
    ]
    if not theme_dirs:
        return True

    all_valid = True
    seen_ids = {}
    seen_names = {}

    for theme_dir in theme_dirs:
        theme_file = theme_dir / "theme.json"
        try:
            with open(theme_file) as f:
                theme_data = json.load(f)
                if not validate_theme(theme_data, f"{theme_dir.name}/theme.json"):
                    all_valid = False

                theme_id = theme_data.get("id")
                if theme_id:
                    if theme_id in seen_ids:
                        print(
                            f"Duplicate theme ID '{theme_id}' found in {theme_dir.name} "
                            f"(previously in {seen_ids[theme_id]})",
                            file=sys.stderr,
                        )
                        all_valid = False
                    else:
                        seen_ids[theme_id] = theme_dir.name

                theme_name = theme_data.get("name")
                if theme_name:
                    if theme_name in seen_names:
                        print(
                            f"Duplicate theme name '{theme_name}' found in {theme_dir.name} "
                            f"(previously in {seen_names[theme_name]})",
                            file=sys.stderr,
                        )
                        all_valid = False
                    else:
                        seen_names[theme_name] = theme_dir.name

        except json.JSONDecodeError as e:
            print(f"JSON parse error in {theme_file}: {e}", file=sys.stderr)
            all_valid = False
        except Exception as e:
            print(f"Error reading {theme_file}: {e}", file=sys.stderr)
            all_valid = False

    return all_valid


def load_themes(themes_dir: Path) -> list[dict]:
    """Load all theme folders."""
    themes = []

    if not themes_dir.exists():
        return themes

    for theme_dir in themes_dir.iterdir():
        if not theme_dir.is_dir():
            continue
        theme_file = theme_dir / "theme.json"
        if not theme_file.exists():
            continue

        try:
            with open(theme_file) as f:
                theme_data = json.load(f)
                theme_data["_dirname"] = theme_dir.name
                report = check_wcag.theme_report(theme_data)
                if report:
                    theme_data["_wcag_badge"] = check_wcag.badge_markdown(report)
                themes.append(theme_data)
        except (json.JSONDecodeError, Exception) as e:
            print(f"Error reading {theme_file}: {e}", file=sys.stderr)
            sys.exit(1)

    return sorted(themes, key=lambda t: t.get("name", ""))


def generate_readme(validate_only: bool = False) -> int:
    """Generate README.md from template and plugin/theme data."""
    repo_root = REPO_ROOT
    plugins_dir = repo_root / "plugins"
    themes_dir = repo_root / "themes"
    output_file = repo_root / "README.md"

    plugins_valid = validate_all_plugins()
    themes_valid = validate_all_themes(themes_dir)

    if not plugins_valid or not themes_valid:
        return 1

    if validate_only:
        print("Validation successful!")
        return 0

    categories_dict = defaultdict(list)
    for plugin in load_plugins(plugins_dir):
        categories_dict[plugin.get("category", "uncategorized")].append(plugin)

    categories = [
        {"name": category_name.title(), "plugins": categories_dict[category_name]}
        for category_name in sorted(categories_dict)
    ]
    apps = [{**app, "plugins": load_plugins(repo_root / app["dir"])} for app in APPS]

    themes = load_themes(themes_dir)

    env = Environment(loader=FileSystemLoader(repo_root))
    template = env.get_template("README_TEMPLATE.md")

    try:
        rendered = template.render(categories=categories, apps=apps, themes=themes)
    except Exception as e:
        print(f"Error rendering template: {e}", file=sys.stderr)
        return 1

    warning = "<!-- DO NOT EDIT THIS FILE, EDIT README_TEMPLATE.md, this README.md is auto generated. -->"
    rendered = warning + "\n\n" + rendered

    try:
        with open(output_file, "w") as f:
            f.write(rendered)
        print(f"Successfully generated {output_file}")
        return 0
    except Exception as e:
        print(f"Error writing output file: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    validate_only = "--validate" in sys.argv
    sys.exit(generate_readme(validate_only))
