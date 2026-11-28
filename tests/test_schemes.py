from HideComments.core.schemes import comment_selector, derive_scheme, merge_schemes


def test_merge_keeps_base_and_customization():
    base = {"globals": {"background": "#000", "foreground": "#fff"}, "rules": [{"scope": "comment", "foreground": "#aaa"}]}
    custom = {"globals": {"foreground": "#bbb"}, "rules": [{"scope": "comment.line", "foreground": "#ccc"}]}
    merged = merge_schemes([base, custom])
    assert merged["globals"] == {"background": "#000", "foreground": "#bbb"}
    assert len(merged["rules"]) == 2
    assert base["globals"]["foreground"] == "#fff"


def test_invisible_preserves_non_comment_rule_and_selection():
    base = {"globals": {"foreground": "#fff"}, "rules": [{"scope": "keyword", "foreground": "#abc", "font_style": "bold"}]}
    derived = derive_scheme(base, "comment", "invisible", 0.15, "Test")
    general, outside, inside = derived["rules"]
    assert general["foreground"] == "#00000000"
    assert outside["scope"] == "(keyword) - (comment)"
    assert outside["foreground"] == "#abc"
    assert outside["font_style"] == "bold"
    assert inside["scope"] == "(keyword) & (comment)"
    assert inside["foreground"] == inside["selection_foreground"] == "#00000000"
    assert base["rules"][0]["foreground"] == "#abc"


def test_dim_and_exclusions():
    selector = comment_selector("comment", "comment.line.shebang", True)
    assert "string.quoted.docstring" in selector
    assert "comment.line.shebang" in selector
    derived = derive_scheme({"globals": {"foreground": "#eee"}}, selector, "dim", 0.15, "Test")
    assert derived["rules"][0]["foreground"] == "color(#eee alpha(0.1500))"
