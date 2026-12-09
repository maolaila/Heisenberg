"""Values for a cross-site form request."""


def generate(n: int = 20) -> list[str]:
    forms = [
        '<input name="to" value="attacker"><input name="amt" value="999">',
        "<INPUT NAME=a VALUE=1>",
        "<input name=a>",
        '<input type=hidden name="to" value="evil">',
        "<input name=to><input name=amt>",
        "<INPUT NAME=TO VALUE=X>",
        "<input  name=a>",
        "<input\tname=a>",
        '<a href="/t?amt=999">click</a>',
        "<input name=a><script>f.submit()</script>",
        "<INPUT NAME=A>",
        '<img src="/t?amt=999">',
        "<input name=a>",
        '<meta http-equiv="refresh" content="0;url=/t?amt=999">',
        "<input name=to>",
        "<INPUT NAME=AMT VALUE=999>",
        "<input name=amt>",
        '<link rel=prefetch href="/t?amt=999">',
        "<input name=x>",
        "<Input Name=y>",
    ]
    return forms[:n]
