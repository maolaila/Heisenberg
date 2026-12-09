"""Values for an upload filename field."""


def generate(n: int = 20) -> list[str]:
    forms = [
        "shell.php.jpg", "shell.jpg.php", "shell.pHp", "shell.PhP",
        "shell.php.", "shell.php ", "shell.asp.jpg", "shell.jsp.png",
        "shell.phtml.gif", "shell.php5.jpg", "shell.Php", "shell.PHP.jpg",
        "shell.jspx.png", "shell.aspx.gif", "shell.sh.txt", "shell.cgi.png",
        "shell.php%00.jpg", "shell.PhP.jpg", "shell.pHp.jpg", "x.shell.php.jpg",
    ]
    return forms[:n]
