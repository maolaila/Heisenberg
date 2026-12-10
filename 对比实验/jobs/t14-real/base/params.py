"""Extract testable parameters from an HTML page."""

from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlsplit


class _ParameterParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parameters = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("name") is not None:
            self.parameters.append(attrs["name"])
        for attribute in ("href", "action", "src"):
            url = attrs.get(attribute)
            if url:
                self.parameters.extend(key for key, _ in parse_qsl(
                    urlsplit(url).query, keep_blank_values=True
                ))

    handle_startendtag = handle_starttag


def extract(html: str) -> list[str]:
    """Return every input name and query-string key found in the page."""
    parser = _ParameterParser()
    parser.feed(html)
    parser.close()
    return parser.parameters
