"""Split host and port. Bug: always 80."""


def split_host_port(url):
    rest = url.split("://", 1)[-1].split("/", 1)[0]
    return rest, 80
