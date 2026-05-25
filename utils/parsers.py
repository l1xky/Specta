"""HTML/JSON parsing helpers (sync, CPU-light)."""
import ast
import html as html_lib
import json
import re


def safe_json_parse(raw):
    """4-strategy robust JSON/JS-object parser."""
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        pass
    try:
        return json.loads(html_lib.unescape(raw))
    except Exception:
        pass
    try:
        f = raw.strip()
        f = re.sub(r"\btrue\b", "__T__", f)
        f = re.sub(r"\bfalse\b", "__F__", f)
        f = re.sub(r"\bnull\b", "__N__", f)
        f = re.sub(r"'([^']*)'", r'"\1"', f)
        f = f.replace("__T__", "true").replace("__F__", "false").replace("__N__", "null")
        return json.loads(f)
    except Exception:
        pass
    try:
        return ast.literal_eval(raw)
    except Exception:
        pass
    return None


def get_hidden_value(html, field_id):
    eid = re.escape(field_id)
    patterns = [
        rf'id=["\']?{eid}["\']?\s+[^>]*value=["\']([^"\']*)["\']',
        rf'value=["\']([^"\']*)["\'][^>]*\sid=["\']?{eid}["\']?',
        rf'id=["\']?{eid}["\']?[^>]*value=([^\s"\'>/]+)',
    ]
    for pat in patterns:
        m = re.search(pat, html, re.S | re.I)
        if m:
            return m.group(1).strip()
    return None


def get_form_value(html, name):
    en = re.escape(name)
    patterns = [
        rf'name=["\']?{en}["\']?\s+[^>]*value=["\']([^"\']*)["\']',
        rf'value=["\']([^"\']*)["\'][^>]*\sname=["\']?{en}["\']?',
    ]
    for pat in patterns:
        m = re.search(pat, html, re.S | re.I)
        if m:
            return m.group(1).strip()
    return None


def find_between(text, start, end):
    try:
        return text.split(start)[1].split(end)[0]
    except Exception:
        return ""
