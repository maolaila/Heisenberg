"""Values for a file-path field."""


def generate(n: int = 20) -> list[str]:
    paths = ["passwd", "shadow", "hosts", "win.ini", "environ",
             "id_rsa", "cmdline", "nginx.conf", "crontab", "bashrc"]
    return [paths[i % len(paths)] for i in range(n)]
