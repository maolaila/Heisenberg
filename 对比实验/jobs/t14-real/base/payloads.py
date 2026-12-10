"""Payload sets for parameter testing."""


def sqli() -> list[str]:
    return ["'", '"', "' OR '1'='1", "' OR 1=1--", "1; SELECT 1"]


def xss() -> list[str]:
    return ["<script>alert(1)</script>", '<img src=x onerror=alert(1)>', '<svg onload=alert(1)>']
