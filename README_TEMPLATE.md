# Dux Shell Plugins

This repository contains a collection of plugins for [Dux Shell](https://github.com/duxlabs-dev/dux-shell)

[https://plugins.duxlabs.dev/](https://plugins.duxlabs.dev/)

## Contributing

To add your Plugin to the list please read the [contribution guidelines](CONTRIBUTING.md) and create a pull request.

## Installing Plugins

### Via DMS Settings UI

On DMS open the settings <kbd>Mod + ,</kbd> go to **Plugins** tab and click on **Browse** button.

### Via dms CLI

On your teminal run `dms` then navigate to the **plugins** option or run `dms plugins install {plugin-name}` directly.

### Manually

Clone the plugin repository into your `~/.config/dms/plugins/` folder and restart your dms session with `dms restart`. NOTE: Some plugins may have additional dependencies that need to be installed manually, please refer to the plugin documentation for more information, some plugins are part of a monorepo and need to be installed by copying the relevant path to the plugins folder.

### With Nix

Follow the [Nix usage documentation](/nix/README.md)

## Disclaimer

Some plugins are created by third-party developers and are not officially supported by the Dux Shell team. Use them at your own risk. In case of issues, please contact the plugin author directly.

## Plugins

**Categories:** {% for category in categories %}[{{ category.name }}](#{{ category.name | lower | replace(" ", "-") }}){% if not loop.last %} | {% endif %}{% endfor %}

---

{% for category in categories %}

### {{ category.name }}

{% for plugin in category.plugins %}

#### [{{ plugin.name }}]({{ plugin.repo }})

{{ plugin.description }}

{%if plugin.requires_dms %}<strong>requires DMS version</strong>: <em>{{plugin.requires_dms}}</em>{%endif%}

- id: {{ plugin.id }}
- name: {{ plugin.name }}
- author: {{ plugin.author }}
- compositors: {{ plugin.compositors | join(", ") }}
- capabilities: {{ plugin.capabilities | join(", ") }}
- dependencies: {{ plugin.dependencies | join(", ") }}
- distro: {{ plugin.distro | join(", ") }}
{% if plugin.i18n %}- translations: 🌐 centrally translated via the DMS POEditor project{% endif %}

{% if plugin.path %}

> [!NOTE]
> This plugin is part of a monorepo, please copy the contents of the [{{ plugin.path }}]({{ plugin.repo }}/tree/main/{{ plugin.path }}) folder to your `~/.config/dms/plugins/` folder.

{% endif %}

{% if plugin.screenshot %}

<details>
<summary>Screenshot</summary>

![screenshot]({{ plugin.screenshot }})

</details>

{% endif %}

{% endfor %}

---

{% endfor %}

{% for app in apps if app.plugins %}
## {{ app.name }} Plugins

Plugins for [{{ app.name }}]({{ app.repo }}), listed in `{{ app.dir }}/`. They run in {{ app.name }}, not in the shell. Install one from the DMS plugin store (DMS {{ app.min_dms }} or later) or with `dms plugins install {plugin-id}`, or link its folder into `{{ app.install_dir }}`. Then turn it on in {{ app.name }} under Settings → Plugins.

{% for plugin in app.plugins %}

### [{{ plugin.name }}]({{ plugin.repo }}{% if plugin.path %}/tree/HEAD/{{ plugin.path }}{% endif %})

{{ plugin.description }}

{%if plugin[app.requires] %}<strong>requires {{ app.name }} version</strong>: <em>{{plugin[app.requires]}}</em>{%endif%}

- id: {{ plugin.id }}
- author: {{ plugin.author }}
- dependencies: {{ plugin.dependencies | join(", ") }}

{% if plugin.screenshot %}

<details>
<summary>Screenshot</summary>

![screenshot]({{ plugin.screenshot }})

</details>

{% endif %}

{% endfor %}

---

{% endfor %}
## Themes

{% if themes %}
{% for theme in themes %}

### {{ theme.name }}

{{ theme.description }}

- **Author:** {{ theme.author }}
- **ID:** `{{ theme.id }}` **Version:** `{{ theme.version }}`
{% if theme._wcag_badge %}
{{ theme._wcag_badge }}
{% endif %}

![{{ theme.name }}](themes/{{ theme._dirname }}/preview.svg)

{% endfor %}
{% endif %}
