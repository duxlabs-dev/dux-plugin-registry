"""Dux apps other than the shell with plugins in this registry, each in its own folder beside plugins/."""

from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent

# capability: what entries in the folder must list, and no entry elsewhere may.
# requires: the entry field holding the app version a plugin needs, in place of requires_dms.
# dependency: what every entry must list in dependencies.
# guide: the plugin API guide in the app's repo, staged for the automated review.
# min_dms: the first DMS release whose store installs into the app.
APPS = [
    {
        "name": "Dux Edit",
        "repo": "https://github.com/duxlabs-dev/dux-edit",
        "dir": "edit/plugins",
        "capability": "dux-edit",
        "requires": "requires_dux_edit",
        "dependency": "dedit",
        "guide": "PLUGINS.md",
        "install_dir": "~/.config/dux/edit/plugins/",
        "min_dms": "2.2.0",
    },
]

PLUGIN_ROOTS = ["plugins", *(app["dir"] for app in APPS)]
PLUGIN_DIRS = [REPO_ROOT / root for root in PLUGIN_ROOTS]
