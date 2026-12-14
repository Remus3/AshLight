"""The one count-and-noun helper (PLURAL-ONE-FORM).

A leaf module: it imports nothing, so any server/al module may use it.
"""


def plural(n, one, many=None):
    """'<n> <one>' when n is 1, else '<n> <many>' (default: one + 's')."""
    return f"{n} {one if n == 1 else (many or one + 's')}"
