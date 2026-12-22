"""Repair of one extraction defect, shared by extract.py (table cells), clean.py (paragraphs), build.py
(warning) and qa/gate.py (check), so that all four use the same pattern.

The text layer gives "2⋅10^{−6}" as "2", then "10⋅" and the exponent: "2 $10⋅^{−6}$". The repair puts
the dot back between the 2 and the 10, which is what the page prints; the result shows in
ex/src.txt and ex/tables.json, where it can be checked."""
import re

OLD_10N = re.compile(r"(\d+(?:,\d+)?) \$10⋅\^\{([^{}]*)\}\$")


def fix_ten_power(t):
    return OLD_10N.sub(r"$\1⋅10^{\2}$", t)
