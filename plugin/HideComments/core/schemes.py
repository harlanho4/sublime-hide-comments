"""Pure color-scheme derivation, without editor or filesystem dependencies."""

from copy import deepcopy


def merge_schemes(parts):
    result = {"variables": {}, "globals": {}, "rules": []}
    for part in parts:
        for key, value in part.items():
            if key in ("variables", "globals"):
                result[key].update(deepcopy(value))
            elif key == "rules":
                result[key].extend(deepcopy(value))
            else:
                result[key] = deepcopy(value)
    return result


def comment_selector(include, exclude="", docstrings=False):
    if docstrings:
        include = "({}) | string.quoted.docstring".format(include)
    if exclude:
        return "({}) - ({})".format(include, exclude)
    return include


def derive_scheme(base, selector, mode, opacity, name):
    """Split each original rule into outside and inside the target selector.

    Rewriting existing rules preserves the specificity of nested comment scopes.
    A general target rule handles comments lacking an original foreground rule.
    """
    result = deepcopy(base)
    result["name"] = name
    result.pop("uuid", None)
    alpha = 0.0 if mode == "invisible" else max(0.0, min(1.0, float(opacity)))

    def fade(value):
        if mode == "invisible":
            return "#00000000"
        if isinstance(value, list):
            return [fade(color) for color in value]
        return "color({} alpha({:.4f}))".format(value, alpha)

    default = result.get("globals", {}).get("foreground", "#808080")
    general = {
        "scope": selector,
        "foreground": fade(default),
        "selection_foreground": fade(default),
        "font_style": "",
    }
    rules = [general]
    for rule in result.get("rules", []):
        scope = rule.get("scope")
        if not isinstance(scope, str) or not scope.strip():
            rules.append(rule)
            continue
        outside = deepcopy(rule)
        outside["scope"] = "({}) - ({})".format(scope, selector)
        inside = deepcopy(rule)
        inside["scope"] = "({}) & ({})".format(scope, selector)
        if "foreground" in inside:
            inside["foreground"] = fade(inside["foreground"])
        if "selection_foreground" in inside:
            inside["selection_foreground"] = fade(inside["selection_foreground"])
        elif "foreground" in inside:
            inside["selection_foreground"] = inside["foreground"]
        inside.pop("foreground_adjust", None)
        inside["font_style"] = ""
        rules.extend([outside, inside])
    result["rules"] = rules
    return result
