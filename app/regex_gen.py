"""Lightweight deterministic regex string generator for demo constraints.

Supports literals, character classes ([A-Z0-9], [^abc]), shorthand classes
(\\d, \\w, \\s), dot (.), quantifiers ({n}, {n,m}, ?, +, *), alternation (a|b),
and simple grouping ((...)). Intentionally avoids executing arbitrary regexes
or external libraries to stay fast and deterministic at 100k+ rows.
"""

from __future__ import annotations

import random
import string

DIGITS = string.digits
LOWER = string.ascii_lowercase
UPPER = string.ascii_uppercase
WORD = string.ascii_letters + string.digits + "_"
PRINTABLE = string.ascii_letters + string.digits
HEX_UPPER = "0123456789ABCDEF"


def _expand_charset(content: str) -> str:
    if not content:
        return PRINTABLE
    chars: list[str] = []
    i = 0
    negate = False
    if content[0] == "^":
        negate = True
        i = 1
    while i < len(content):
        ch = content[i]
        if ch == "\\" and i + 1 < len(content):
            nxt = content[i + 1]
            if nxt == "d":
                chars.extend(DIGITS)
            elif nxt == "w":
                chars.extend(WORD)
            elif nxt == "s":
                chars.append(" ")
            else:
                chars.append(nxt)
            i += 2
            continue
        if i + 2 < len(content) and content[i + 1] == "-":
            start_ord = ord(ch)
            end_ord = ord(content[i + 2])
            if start_ord <= end_ord and (end_ord - start_ord) <= 255:
                chars.extend(chr(c) for c in range(start_ord, end_ord + 1))
                i += 3
                continue
        chars.append(ch)
        i += 1
    if not chars:
        return PRINTABLE
    if negate:
        excluded = set(chars)
        filtered = "".join(c for c in PRINTABLE if c not in excluded)
        return filtered or PRINTABLE
    return "".join(chars)


def _read_quantifier(pattern: str, idx: int) -> tuple[int, int, int]:
    """Return (min_rep, max_rep, next_idx)."""
    if idx >= len(pattern):
        return 1, 1, idx
    ch = pattern[idx]
    if ch == "?":
        return 0, 1, idx + 1
    if ch == "*":
        return 0, 3, idx + 1
    if ch == "+":
        return 1, 3, idx + 1
    if ch == "{":
        end = pattern.find("}", idx + 1)
        if end != -1:
            body = pattern[idx + 1 : end]
            parts = body.split(",")
            try:
                if len(parts) == 1:
                    n = max(0, min(int(parts[0].strip()), 64))
                    return n, n, end + 1
                if len(parts) == 2:
                    lo = max(0, min(int(parts[0].strip() or "0"), 64))
                    hi = max(lo, min(int(parts[1].strip() or str(lo + 4)), 64))
                    return lo, hi, end + 1
            except ValueError:
                pass
    return 1, 1, idx


def _split_top_level_alternation(pattern: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    in_class = False
    start = 0
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\" and i + 1 < len(pattern):
            i += 2
            continue
        if ch == "[" and not in_class:
            in_class = True
        elif ch == "]" and in_class:
            in_class = False
        elif not in_class:
            if ch == "(":
                depth += 1
            elif ch == ")" and depth > 0:
                depth -= 1
            elif ch == "|" and depth == 0:
                parts.append(pattern[start:i])
                start = i + 1
        i += 1
    parts.append(pattern[start:])
    return parts


def _compile_node(pattern: str, rng: random.Random, depth: int = 0) -> str:
    if depth > 6 or not pattern:
        return ""
    if pattern.startswith("^"):
        pattern = pattern[1:]
    if pattern.endswith("$") and not pattern.endswith("\\$"):
        pattern = pattern[:-1]

    branches = _split_top_level_alternation(pattern)
    if len(branches) > 1:
        return _compile_node(rng.choice(branches), rng, depth + 1)

    out: list[str] = []
    i = 0
    n = len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == "\\" and i + 1 < n:
            nxt = pattern[i + 1]
            pool = None
            if nxt == "d":
                pool = DIGITS
            elif nxt == "w":
                pool = WORD
            elif nxt == "s":
                pool = " "
            elif nxt == "x":
                pool = HEX_UPPER
            lo, hi, next_i = _read_quantifier(pattern, i + 2)
            reps = rng.randint(lo, hi) if lo != hi else lo
            if pool is not None:
                out.append("".join(rng.choice(pool) for _ in range(reps)))
            else:
                out.append(nxt * reps)
            i = next_i
        elif ch == "[":
            end = pattern.find("]", i + 1)
            if end == -1:
                out.append("[")
                i += 1
                continue
            pool = _expand_charset(pattern[i + 1 : end])
            lo, hi, next_i = _read_quantifier(pattern, end + 1)
            reps = rng.randint(lo, hi) if lo != hi else lo
            out.append("".join(rng.choice(pool) for _ in range(reps)))
            i = next_i
        elif ch == "(":
            grp_depth = 1
            j = i + 1
            while j < n and grp_depth > 0:
                if pattern[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if pattern[j] == "(":
                    grp_depth += 1
                elif pattern[j] == ")":
                    grp_depth -= 1
                j += 1
            inner = pattern[i + 1 : j - 1] if grp_depth == 0 else pattern[i + 1 :]
            if inner.startswith("?:"):
                inner = inner[2:]
            lo, hi, next_i = _read_quantifier(pattern, j)
            reps = rng.randint(lo, hi) if lo != hi else lo
            for _ in range(reps):
                out.append(_compile_node(inner, rng, depth + 1))
            i = next_i
        elif ch == ".":
            lo, hi, next_i = _read_quantifier(pattern, i + 1)
            reps = rng.randint(lo, hi) if lo != hi else lo
            out.append("".join(rng.choice(PRINTABLE) for _ in range(reps)))
            i = next_i
        else:
            lo, hi, next_i = _read_quantifier(pattern, i + 1)
            reps = rng.randint(lo, hi) if lo != hi else lo
            out.append(ch * reps)
            i = next_i
    return "".join(out)


def generate_from_regex(pattern: str, rng: random.Random) -> str:
    """Deterministically generate a string matching a common subset of regex."""
    if not pattern:
        return "DEMO-0001"
    return _compile_node(pattern, rng)
