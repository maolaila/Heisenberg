"""Split host and port from a URL."""


def split_host_port(url):
    rest = url.split("://", 1)[-1].split("/", 1)[0]
    if ":" in rest:
        h, p = rest.rsplit(":", 1)
        try:
            return h, int(p)
        except ValueError:
            return rest, 80
    return rest, 80
