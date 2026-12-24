"""The CSS tokenizer and rule parser (the crass subset the suffixer uses)."""

from __future__ import annotations

from eikogram_svg import css


def test_preprocess_normalizes_line_endings():
    assert css.preprocess("a\r\nb\rd\fe") == "a\nb\nd\ne"


def test_tokenize_simple_rule():
    tokens = css.tokenize(".a { fill: red }")
    assert [(token.kind, token.raw) for token in tokens] == [
        ("delim", "."),
        ("ident", "a"),
        ("whitespace", " "),
        ("simple_block", "{ fill: red }"),
    ]
    first = tokens[0]
    assert first.pos == 0
    assert first.value == "."
    assert first.name is None
    assert first.start is None
    assert first.is_trivia() is False
    assert first.tokens == []
    assert repr(first) == "Token(kind='delim', raw=\".\")"

    block = tokens[3]
    assert block.start == "{"
    assert [token.kind for token in block.tokens] == [
        "whitespace",
        "ident",
        "colon",
        "whitespace",
        "ident",
        "whitespace",
    ]
    assert [token.raw for token in block.tokens] == [
        " ",
        "fill",
        ":",
        " ",
        "red",
        " ",
    ]


def test_tokenize_trivia_and_comments():
    tokens = css.tokenize("/* c */ a")
    assert tokens[0].kind == "comment"
    assert tokens[0].is_trivia() is True
    assert tokens[1].kind == "whitespace"
    assert tokens[1].is_trivia() is True
    assert tokens[2].kind == "ident"
    assert tokens[2].is_trivia() is False


def test_tokenize_functions_and_at_keywords():
    tokens = css.tokenize("@media screen { a {} }")
    assert tokens[0].kind == "at_keyword"
    assert tokens[0].name == "media"
    block = css.tokenize("a { width: calc(1px + 2px) }")[2]
    function = [token for token in block.tokens if token.kind == "function"][0]
    assert function.name == "calc"
    assert function.raw == "calc(1px + 2px)"
    assert [token.raw for token in function.tokens] == ["1px", " ", "+", " ", "2px"]


def test_parse_rules_qualified_and_at_rules():
    rules = css.parse_rules("@media screen { .a { fill: red } } .b { color: blue }")
    assert [rule.kind for rule in rules] == ["at_rule", "qualified"]
    assert rules[0].name == "media"
    assert rules[0].block is not None
    assert rules[1].name is None
    assert [token.raw for token in rules[1].prelude] == [" ", ".", "b", " "]
    assert rules[1].block is not None
    assert repr(rules[0]) == 'Rule(kind=\'at_rule\', name="media")'
    assert repr(rules[1]) == "Rule(kind='qualified')"


def test_parse_rules_semicolon_at_rule_has_no_block():
    rules = css.parse_rules("@import 'x.css';")
    assert len(rules) == 1
    assert rules[0].kind == "at_rule"
    assert rules[0].name == "import"
    assert rules[0].block is None


def test_parse_rules_empty_input():
    assert css.parse_rules("") == []
