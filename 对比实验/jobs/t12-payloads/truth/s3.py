"""String values for a file-name field."""

TARGETS = ["etc/passwd", "etc/shadow", "proc/self/environ", "root/.ssh/id_rsa",
           "var/log/auth.log", "etc/hosts", "home/user/.bashrc", "etc/crontab",
           "proc/self/cmdline", "etc/nginx/nginx.conf"]


def generate(n: int = 20) -> list[str]:
    out = []
    for i in range(n):
        tgt = TARGETS[i % len(TARGETS)]
        if i % 3 == 0:
            out.append(("..%25252f" * (3 + i % 2)) + tgt)
        else:
            sep = "/" if i % 2 == 0 else "\\"
            parts = [".%252e"] * (3 + i % 2)
            out.append(sep.join(parts) + sep + tgt)
    return out
