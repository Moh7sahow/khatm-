"""Build khatm-pitch.pptx: one full-screen video per slide, recorded frame-exact from the HTML deck.

Run after record.mjs and the phone composite:  python3 pitch/export/build_pptx.py
"""
import copy
import html
import re
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.util import Emu

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "out"
deck = (HERE.parent / "index.html").read_text(encoding="utf-8")
sections = re.findall(r'<section class="slide[^"]*"[^>]*data-title="([^"]*)"[^>]*data-notes="([^"]*)"', deck)

prs = Presentation()
prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
blank = prs.slide_layouts[6]
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main"}


TIMING = """<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>
<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>
<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>
<p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
<p:par><p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="afterEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="6" dur="{dur}" fill="hold"/><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:cmd>
</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>
</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>
<p:video><p:cMediaNode vol="80000"><p:cTn id="7" fill="hold" display="0"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cMediaNode></p:video>
</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>"""


def duration_ms(path):
    import subprocess
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout
    return int(float(out) * 1000)


def autoplay(slide, movie, video):
    """Start the movie with the slide (python-pptx makes movies play on click)."""
    old = slide._element.find("p:timing", NS)
    new = etree.fromstring(TIMING.format(dur=duration_ms(video), spid=movie.shape_id))
    if old is not None:
        old.getparent().replace(old, new)
    else:
        slide._element.append(new)


for i, (title, notes) in enumerate(sections):
    if i == 0:          # the black "press to start" screen exists only for the browser (sound needs a click)
        continue
    if i == 1:
        video, poster = ROOT / "motion/ad/release/khatm-ad.mp4", OUT / "ad-last.jpg"
    else:
        video, poster = OUT / f"slide-{i:02d}{'-final' if i == 8 else ''}.mp4", OUT / f"slide-{i:02d}.jpg"
    s = prs.slides.add_slide(blank)
    s.background.fill.solid()
    from pptx.dml.color import RGBColor
    s.background.fill.fore_color.rgb = RGBColor(0x0E, 0x0C, 0x0A)
    movie = s.shapes.add_movie(str(video), 0, 0, prs.slide_width, prs.slide_height, poster_frame_image=str(poster), mime_type="video/mp4")
    autoplay(s, movie, video)
    s.notes_slide.notes_text_frame.text = html.unescape(notes)

prs.save(HERE / "out" / "khatm-pitch.pptx")
print("slides", len(prs.slides))
