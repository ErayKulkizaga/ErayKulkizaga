import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_profile as bp


def test_ascii_maps_dark_to_dense_and_trims(tmp_path):
    img = Image.new("L", (40, 40), 255)
    img.paste(0, (10, 10, 30, 30))
    p = tmp_path / "a.png"
    img.save(p)
    art = bp.image_to_ascii(p, cols=20)
    assert art and all(len(line) <= 20 for line in art)
    assert "@" in "".join(art)
    assert art[0].strip() and art[-1].strip()  # blank rows trimmed


def test_svg_is_valid_xml_and_escapes():
    stats = {"repos": "1", "contributions": "3", "prs": "5 (4 merged)", "loc": "10 (12++, 2--)"}
    svg = bp.render_svg(["<&>"], stats, "dark")
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert "&lt;&amp;&gt;" in svg


def test_no_newlines_inside_text_elements():
    stats = {"repos": "1", "contributions": "3", "prs": "5 (4 merged)", "loc": "10 (12++, 2--)"}
    svg = bp.render_svg(["ab", "cd"], stats, "light")
    assert svg.count("\n") == 1  # only the trailing newline
