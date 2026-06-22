"""Render assistant/user message text as safe markdown (bold, lists, code, links…)."""
import bleach
import markdown as _md
from django import template
from django.utils.safestring import mark_safe

register = template.Library()

_TAGS = ["p", "br", "strong", "em", "b", "i", "u", "del", "code", "pre",
         "blockquote", "ul", "ol", "li", "a", "h1", "h2", "h3", "h4",
         "hr", "table", "thead", "tbody", "tr", "th", "td"]
_ATTRS = {"a": ["href", "title", "rel", "target"]}


@register.filter(name="md")
def md(text):
    if not text:
        return ""
    html = _md.markdown(str(text), extensions=["extra", "nl2br", "sane_lists"])
    clean = bleach.clean(html, tags=_TAGS, attributes=_ATTRS, strip=True)
    return mark_safe(clean)
