"""Where Microsoft Word is: its MathML-to-OMML stylesheet, on macOS and on Windows.

build.py converts every equation with Word's own stylesheet (MathML -> OMML); qa/gate.py 0 and
setup.sh check that it is there.  The environment variable MML2OMML_XSL names the file directly,
for an Office installed in an unusual place.

usage: venv/bin/python scripts/wordpath.py   prints the stylesheet path, or a warning and exit 1
"""
import glob
import os
import sys

ENV = "MML2OMML_XSL"
MAC_XSL = "/Applications/Microsoft Word.app/Contents/Resources/mathml2omml.xsl"
# Click-to-Run installs use root/OfficeNN, MSI installs OfficeNN directly
WIN_PATTERNS = ("Microsoft Office/root/Office*/MML2OMML.XSL", "Microsoft Office/Office*/MML2OMML.XSL")


def is_windows():
    return os.name == "nt"


def candidates():
    """Stylesheet paths to try, best first."""
    if os.environ.get(ENV):
        return [os.environ[ENV]]
    if not is_windows():
        return [MAC_XSL]
    roots = []
    for var in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        r = os.environ.get(var)
        if r and r not in roots:
            roots.append(r)
    for r in (r"C:\Program Files", r"C:\Program Files (x86)"):
        if r not in roots:
            roots.append(r)
    found = []
    for r in roots:
        for pat in WIN_PATTERNS:
            # newest Office first: Office16 before Office15
            found += sorted((os.path.normpath(f) for f in glob.glob(os.path.join(r, pat))), reverse=True)
    return found or [os.path.join(roots[0], WIN_PATTERNS[0])]


def mml2omml_xsl():
    """Path of Word's MathML-to-OMML stylesheet, or None when Word is not found."""
    for c in candidates():
        if os.path.isfile(c):
            return c
    return None


def word_registered():
    """Windows: is Word's COM class (Word.Application) registered?  Elsewhere: None (not checked)."""
    if not is_windows():
        return None
    import winreg
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
        return True
    except OSError:
        return False


def missing():
    """Why Word is not usable, or "" when it is."""
    if mml2omml_xsl() is None:
        where = os.environ.get(ENV) or (MAC_XSL if not is_windows() else "MML2OMML.XSL under Program Files")
        return f"Microsoft Word not found ({where}); set {ENV} to Word's MathML-to-OMML stylesheet"
    if word_registered() is False:
        return "Microsoft Word is not registered for automation (Word.Application); repair the Office install"
    return ""


if __name__ == "__main__":
    why = missing()
    if why:
        print(f"WARNING: {why}. Word is needed to convert equations and export the PDF.")
        sys.exit(1)
    print(f"Word: {mml2omml_xsl()}")
