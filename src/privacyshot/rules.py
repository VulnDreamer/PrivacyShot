"""Local rule storage. Never interpolate user input into diagnostics."""
import json
import os
import re
import tempfile
import warnings
from pathlib import Path


class RuleError(ValueError):
    def __init__(self):
        super().__init__("Invalid local rules or regular expression.")


def default_path():
    return Path.home() / ".privacyshot" / "rules.json"


def compile_rule(rule):
    if not isinstance(rule, dict):
        raise RuleError()
    value = rule.get("text")
    mode = rule.get("mode", "exact")
    if (not isinstance(value, str) or not value.strip() or mode not in ("exact", "regex")
            or not isinstance(rule.get("name", ""), str)
            or any(type(rule.get(key, True)) is not bool for key in ("enabled", "case_sensitive"))):
        raise RuleError()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return re.compile(re.escape(value.strip()) if mode == "exact" else value,
                              0 if rule.get("case_sensitive") else re.I)
    except (re.error, OverflowError, RecursionError, ValueError):
        raise RuleError() from None


def validate(rules):
    if not isinstance(rules, list):
        raise RuleError()
    for rule in rules:
        compile_rule(rule)
    return rules


def load_rules(path=None):
    target = default_path() if path is None else Path(path)
    try:
        return validate(json.loads(target.read_text(encoding="utf-8-sig")))
    except FileNotFoundError:
        if path is None:
            return []
    except (ValueError, OSError, RecursionError):
        pass
    raise RuleError()


def save_rules(rules):
    validate(rules)
    target = default_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(rules, stream, ensure_ascii=False)
        os.replace(tmp, target)
    finally:
        Path(tmp).unlink(missing_ok=True)


def matches(text, rules):
    for rule in rules:
        try:
            pattern = compile_rule(rule)
            if rule.get("enabled", True):
                for hit in pattern.finditer(text):
                    if hit.end() > hit.start():
                        yield hit.start(), hit.end()
        except RuleError:
            # Unvalidated programmatic inputs cannot break an otherwise valid scan.
            continue
