"""Builds the console-guide slides (g00..g17) for the Claude Slides deck.

Each step: one redacted screenshot, hand-drawn marker loops and arrows as an SVG overlay
(coordinates in the screenshot's own 1440x723 frame), and a note card with Do and Why.
Run: python3 scripts/build_guide_slides.py   (rewrites deck/project/slides/g*.html)
"""
import html
import math
import pathlib

SLIDES = pathlib.Path(__file__).resolve().parent.parent / "deck/project/slides"
W, H = 1440, 723  # screenshot frame
COLORS = {"do": "#FBBC05", "no": "#EA4335", "ok": "#34A853"}

# Asset URLs returned by the artifact upload (redacted copies in deck/project/shots/).
BLOB = {
    "01": "/_blob/ef9f9eb87617b3764f568379fdbadc3c", "02": "/_blob/14fae5d262c3f76594893917c5197d6a",
    "03": "/_blob/9a0ecdddaf8f5d09735564826c0c34e0", "04": "/_blob/e84271618516f1ff535b9d9629dd78ab",
    "05": "/_blob/e2ed85476c73d98cb06c718119ae194f", "06": "/_blob/cc97e777a281349bf953d49ef4f37d9f",
    "07": "/_blob/f7577e424461f933d2bd2d091b81c688", "08": "/_blob/8a023f635b38921947d646e41c8fcc3d",
    "09": "/_blob/b0d71a7de02184fd0c4287d915920b59", "10": "/_blob/dd406c6292fd65f006667d960e57327d",
    "11": "/_blob/f84a36065b668b7efb2735602be1c171", "12": "/_blob/6b72d16cbe0cc7b68764047df3119e4f",
    "13": "/_blob/fb1f88505e0189c985ddce11c64870a8", "14": "/_blob/0a373da780d4e5b4f7aa66f29268c5de",
    "15": "/_blob/3a07771f4ed48d40372e871038d15c08", "16": "/_blob/8826f6f6d4c3de377fed202569066b66",
}

# marks: ("loop", (x0, y0, x1, y1), color) circles a control;
#        ("arrow", (tip_x, tip_y), tail_angle_deg, color) points at it (0 = tail to the right, 90 = below);
#        ("x", (cx, cy), color) scribbles out an option not to pick.
STEPS = [
    ("01", "Make an identity for the function", "IAM & Admin › Service accounts",
     "Click <b>+ Create service account</b>.",
     "The function gets its own identity, not the shared default one.",
     [("loop", (488, 90, 685, 120), "do"), ("arrow", (690, 112), 25, "do")]),
    ("02", "Name it, skip the roles", "Create service account",
     "Name it <code>gdg-demo-runtime</code> and say what it runs. Click <b>Create and close</b>.",
     "No project-wide roles. It gets access to one secret later, and nothing else.",
     [("loop", (332, 200, 808, 236), "do"), ("loop", (296, 640, 430, 672), "do"),
      ("arrow", (362, 678), 70, "do"), ("x", (440, 548), "no")]),
    ("03", "Check: no keys", "Service accounts",
     "Find the new row. <b>Key ID</b> says No keys.",
     "No key file means nothing to leak. Cloud Run signs in as it for you.",
     [("loop", (352, 572, 1000, 650), "ok"), ("loop", (1016, 576, 1064, 612), "ok")]),
    ("04", "Store the secret", "Security › Secret Manager › Create secret",
     "Name it <code>gdg-demo-secret</code>, type the value, click <b>Create secret</b>.",
     "The value lives encrypted in one place, not in code or env vars.",
     [("loop", (296, 226, 808, 262), "do"), ("loop", (296, 636, 808, 668), "do"),
      ("arrow", (414, 696), 0, "do")]),
    ("05", "Open the secret's permissions", "Secret: gdg-demo-secret",
     "Version 1 is enabled. Click the <b>Permissions</b> tab.",
     "We grant access on this one secret, not on the whole project.",
     [("loop", (695, 198, 775, 228), "do"), ("arrow", (780, 220), 30, "do")]),
    ("06", "See who already has access", "Permissions › View by principals",
     "Note the default compute account: <b>Editor</b>. Click <b>Grant access</b>.",
     "Editor on the project can read every secret. That is why we don't run as it.",
     [("loop", (1040, 392, 1150, 418), "no"), ("loop", (328, 280, 437, 308), "do"),
      ("arrow", (442, 298), 20, "do")]),
    ("07", "Grant read access to one account", "Grant access to “gdg-demo-secret”",
     "Principal: <code>gdg-demo-runtime</code>. Role: <b>Secret Manager Secret Accessor</b>. Save.",
     "Accessor can read the value only. It can't change or delete the secret.",
     [("loop", (614, 333, 1126, 405), "do"), ("loop", (614, 529, 854, 565), "do"),
      ("arrow", (664, 696), 0, "do")]),
    ("08", "Check the grant", "Permissions",
     "The new row shows <b>Secret Accessor</b> and no inheritance.",
     "It is set on this secret only: if leaked, one secret is exposed, not all.",
     [("loop", (420, 440, 1160, 486), "ok")]),
    ("09", "Start a Cloud Run function", "Cloud Run › Overview › Write a function",
     "Click <b>Python</b>.",
     "A function is a Cloud Run service built from your code. No local tools needed.",
     [("loop", (452, 579, 592, 698), "do"), ("arrow", (598, 640), 20, "do")]),
    ("10", "Name and region", "Create service",
     "Keep <b>inline editor</b>. Name <code>gdg-demo-fn</code>, region <code>europe-west1</code>.",
     "Name and region can't change later.",
     [("loop", (838, 282, 1064, 332), "ok"), ("loop", (296, 430, 1064, 466), "do"),
      ("loop", (296, 488, 1064, 524), "do")]),
    ("11", "Require authentication", "Create service › Authentication",
     "Pick <b>Require authentication</b>. Keep <b>IAM</b> ticked.",
     "Public access lets anyone with the URL run your code on your bill. Now anonymous calls get 403.",
     [("x", (311, 415), "no"), ("loop", (300, 452, 486, 478), "do"),
      ("loop", (324, 496, 612, 520), "do"), ("arrow", (494, 462), -15, "do")]),
    ("12", "Cap scaling, check ingress", "Service scaling › Ingress",
     "Set <b>Maximum instances</b> to 2. Ingress <b>All</b> is fine here: IAM still checks every call.",
     "A cap limits the bill if someone floods it. Pick <b>Internal</b> if only your VPC calls it.",
     [("loop", (688, 227, 1064, 263), "do"), ("arrow", (1070, 250), 15, "do"),
      ("loop", (300, 524, 620, 562), "ok")]),
    ("13", "Read the secret as an env var", "Containers › Variables & Secrets › Reference a secret",
     "Name <code>DEMO_SECRET</code>, secret <code>gdg-demo-secret</code>, version <b>latest</b>. Click <b>Done</b>.",
     "Code reads <code>os.environ</code>. The value never sits in the config.",
     [("loop", (312, 386, 1000, 424), "do"), ("loop", (990, 517, 1048, 549), "do"),
      ("arrow", (1054, 540), 15, "do")]),
    ("14", "Don't keep the default account", "Containers, Networking, Security › Security",
     "Open <b>Security</b>. It shows <b>Default compute service account</b>.",
     "That account is Editor on the whole project: too much for one function.",
     [("loop", (540, 412, 640, 450), "do"), ("loop", (296, 479, 1064, 515), "no"),
      ("arrow", (1070, 500), 15, "no")]),
    ("15", "Run as the narrow account", "Security › Service account",
     "Pick <code>gdg-demo-runtime</code>, then click <b>Create</b>.",
     "The function can now do one thing besides run: read one secret.",
     [("loop", (296, 479, 1064, 515), "ok"), ("loop", (296, 680, 364, 711), "do"),
      ("arrow", (370, 696), 0, "do")]),
    ("16", "Deployed and private", "Service details",
     "Wait for three green ticks. <b>Source</b> holds the sample <code>hello_http</code> code.",
     "Opening the URL without a token returns 403: only invokers get in.",
     [("loop", (290, 185, 545, 262), "ok"), ("loop", (1124, 280, 1170, 304), "do")]),
    ("16", "Clean up after the demo", "Service details › Delete",
     "Delete the service, then the secret, then the service account.",
     "Idle accounts and secrets are just risk. Or run the three gcloud deletes in the notes.",
     [("loop", (654, 62, 744, 92), "no"), ("arrow", (700, 96), 60, "no")]),
]


def pts(points):
    return " ".join(f"{x:.0f},{y:.0f}" for x, y in points)


def stroke(d, color, i, w=9, tag="path"):
    """One marker stroke drawn twice (solid + offset waxy edge) so it reads as crayon."""
    attr = "d" if tag == "path" else "points"
    base = f'pathLength="1" class="draw" style="--d:{i};" fill="none" stroke-linecap="round" stroke-linejoin="round"'
    return (f'<{tag} {attr}="{d}" stroke="{color}" stroke-width="{w}" {base}/>'
            f'<{tag} {attr}="{d}" stroke="{color}" stroke-width="{w * 0.45:.1f}" opacity="0.55" '
            f'transform="translate(2.5,-2)" {base}/>')


def loop(box, color, i):
    x0, y0, x1, y1 = box
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + 18, (y1 - y0) / 2 + 14
    start = math.radians(200)
    p = []
    for k in range(73):  # one full turn plus a 40 degree overshoot, with a slight wobble
        t = start + k / 72 * (2 * math.pi + math.radians(40))
        wob = 1 + 0.035 * math.sin(3 * t + 1) + 0.02 * k / 72
        p.append((cx + rx * wob * math.cos(t), cy + ry * wob * math.sin(t)))
    return stroke(pts(p), color, i, tag="polyline")


def arrow(tip, angle, color, i, length=150):
    tx, ty = tip
    a = math.radians(angle)
    sx, sy = tx + length * math.cos(a), ty + length * math.sin(a)
    # bow the shaft a little, like a hand-drawn stroke
    mx, my = (sx + tx) / 2 - 22 * math.sin(a), (sy + ty) / 2 + 22 * math.cos(a)
    d = f"M{sx:.0f} {sy:.0f} Q{mx:.0f} {my:.0f} {tx:.0f} {ty:.0f}"
    back = math.atan2(my - ty, mx - tx)
    heads = " ".join(
        f"M{tx + 34 * math.cos(back + s):.0f} {ty + 34 * math.sin(back + s):.0f} L{tx:.0f} {ty:.0f}"
        for s in (math.radians(32), math.radians(-32)))
    return stroke(d, color, i, w=10) + stroke(heads, color, i + 0.5, w=10)


def cross(c, color, i, r=22):
    cx, cy = c
    d = f"M{cx - r} {cy - r} C{cx - 5} {cy - 8} {cx + 6} {cy + 9} {cx + r} {cy + r} M{cx + r} {cy - r} C{cx + 7} {cy - 6} {cx - 8} {cy + 8} {cx - r} {cy + r}"
    return stroke(d, color, i, w=9)


def overlay(marks):
    out = []
    for i, m in enumerate(marks):
        kind, color = m[0], COLORS[m[-1]]
        if kind == "loop":
            out.append(loop(m[1], color, i))
        elif kind == "arrow":
            out.append(arrow(m[1], m[2], color, i))
        else:
            out.append(cross(m[1], color, i))
    return (f'<svg class="marks" width="1300" height="653" viewBox="0 0 {W} {H}" '
            f'aria-label="Marker circles and arrows on the screenshot">{"".join(out)}</svg>')


def plain(s):
    return html.unescape(s.replace("<b>", "").replace("</b>", "").replace("<code>", "").replace("</code>", ""))


def slide(n, total, shot, title, where, do, why, marks):
    sid = f"g{n:02d}"
    extra = ""
    if sid == f"g{total:02d}":
        extra = (" Commands: gcloud run services delete gdg-demo-fn --region=europe-west1;"
                 " gcloud secrets delete gdg-demo-secret;"
                 " gcloud iam service-accounts delete gdg-demo-runtime@PROJECT_ID.iam.gserviceaccount.com")
    return f"""<section id="{sid}" class="guide" data-transition="fade">
<div class="ghead up" style="--i:0;"><p class="kicker">Console guide · {n}/{total}</p><h3 class="gtitle">{title}</h3></div>
<div class="gstage">
<div class="shot in" style="--i:1;"><img src="{BLOB[shot]}" alt="Cloud console: {html.escape(where)}">{overlay(marks)}</div>
<div class="note tr in" style="--i:2;">
<p class="where mono">{html.escape(where)}</p>
<p class="nlabel yellow-t">Do</p><p class="ntext">{do}</p>
<p class="nlabel blue-t">Why</p><p class="ntext">{why}</p>
</div>
</div>
<aside>Step {n} of {total}. Where: {plain(where)}. Do: {plain(do)} Why: {plain(why)}{extra}</aside>
</section>
"""


INTRO = """<section id="g00" data-transition="fade">
<div class="title-block">
<p class="kicker up" style="--i:0;">Reference · console guide</p>
<h2 class="up" style="--i:1;">Click by click: one secure function</h2>
<div class="uline green"></div>
</div>
<div class="row" style="flex:1; align-items:center;">
<div class="card tl in" style="--i:2;"><x-icon name="Verified" class="ico"></x-icon><h3>1 · Identity</h3><p>A service account with no project roles.</p><p class="label muted">Steps 1–3</p></div>
<div class="card in" style="--i:3;"><x-icon name="Key" class="ico yellow"></x-icon><h3>2 · Secret</h3><p>One secret, readable by that account only.</p><p class="label muted">Steps 4–8</p></div>
<div class="card tr in" style="--i:4;"><x-icon name="Lock" class="ico green"></x-icon><h3>3 · Function</h3><p>Private, capped, runs as that account.</p><p class="label muted">Steps 9–17</p></div>
</div>
<p class="label muted up" style="--i:5;">Yellow: do this. Red: avoid. Green: check it.</p>
<aside>A reference walk-through in the Cloud console, one screen per slide. Yellow marks are what to click, red marks are the risky defaults to avoid, green marks are what to check afterwards. Screens captured 2026-12-02; the console changes often, so labels may move.</aside>
</section>
"""


def main():
    total = len(STEPS)
    (SLIDES / "g00.html").write_text(INTRO)
    for n, s in enumerate(STEPS, 1):
        (SLIDES / f"g{n:02d}.html").write_text(slide(n, total, *s))
    print(f"wrote g00..g{total:02d}")


if __name__ == "__main__":
    main()
