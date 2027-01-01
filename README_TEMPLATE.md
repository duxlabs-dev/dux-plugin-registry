# Dux plugin registry

![The plugin browser at plugins.duxlabs.dev](docs/screenshots/plugin-registry.png)

Official and third party plugins and themes for Dux Shell

This is the list behind **Settings → Plugins → Browse** and [plugins.duxlabs.dev](https://plugins.duxlabs.dev). The plugin code lives in each author's repo. To report a problem with a plugin, follow its link below.

## Table of Contents

- [Install](#install)
- [Usage](#usage)
- [Plugins](#plugins)
{% for app in apps if app.plugins %}- [{{ app.name }} Plugins](#{{ app.name | lower | replace(" ", "-") }}-plugins)
{% endfor %}- [Themes](#themes)
- [Contributing](#contributing)
- [License](#license)

## Install

With DMS installed, pick a plugin in Settings or install it by ID. For example, to install the Pomodoro timer, run

```sh
dms plugins install dankPomodoroTimer
```

[Nix instructions](nix/README.md)

## Usage

### CLI

```sh
dms plugins browse
dms plugins list
```

The first command browses the registry. The second shows what's installed. Enable the plugin in the app it belongs to. A Dux Edit plugin won't show up on your bar.

## Plugins

[Manifest files](plugins) list the authors, dependencies and supported compositors. Check those before installing a community plugin.

{% for category in categories %}[{{ category.name }}](#{{ category.name | lower | replace(" ", "-") }}){% if not loop.last %} · {% endif %}{% endfor %}

{% for category in categories %}
### {{ category.name }}

| Plugin | ID | Description |
| --- | --- | --- |
{% for plugin in category.plugins -%}
| [{{ plugin.name | replace('|', '&#124;') }}]({{ plugin.repo }}) | `{{ plugin.id }}` | {{ plugin.description | striptags | replace(' \u2014 ', ' · ') | replace('|', '&#124;') | replace('\n',' ') }} |
{% endfor %}
{% endfor %}
{% for app in apps if app.plugins %}
## {{ app.name }} Plugins

Install from DMS {{ app.min_dms }} or newer, then enable in {{ app.name }} under **Settings → Plugins**.

{% for plugin in app.plugins -%}
- [{{ plugin.name }}]({{ plugin.repo }}) (`{{ plugin.id }}`) by {{ plugin.author }}
{% endfor %}
{% endfor %}
## Themes

{% for theme in themes -%}
- [{{ theme.name }}](themes/{{ theme._dirname }}/preview.svg) by {{ theme.author }}{% if theme._wcag_badge %} · {{ theme._wcag_badge }}{% endif %}
{% endfor %}

## Contributing

Ask about submissions in [Issues](https://github.com/duxlabs-dev/dux-plugin-registry/issues). PRs for plugins and themes are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and edit the entry in [plugins](plugins), [edit/plugins](edit/plugins) or [themes](themes). For changes to this page, edit [README_TEMPLATE.md](README_TEMPLATE.md).

## License

UNLICENSED · Copyright © 2027 Dux Labs and contributors. The registry has no repository-wide license. Check each plugin or theme for its own terms.
{# Keep a final newline in the generated file. #}
