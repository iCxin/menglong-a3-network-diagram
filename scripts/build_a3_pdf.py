#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Convert a Menglong-exported EMF into A3 landscape PDF pages.

The diagram is drawn and exported ONLY by Menglong network planning software (梦龙, PertWin.exe).
This helper rasterises the EMF with Windows GDI+ and slices it into N A3
landscape pages, then writes the long PDF and preview images.  Page count
``auto`` is derived from the EMF aspect ratio (about one A3 per slice).

Slices are placed near the equal-width positions but snapped to the blankest
column within a small window, so work arrows/text are less likely to be split.
The default raster width is 4500 px per page and is automatically capped at
50000 px (renderer limit) and ~130 megapixels total (GDI+ memory guard);
pass --width to override within those limits.

Example:
    python build_a3_pdf.py --emf "out/menglong.emf" --out "out/A3.pdf" --pages auto
"""
from __future__ import annotations

import argparse
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz  # type: ignore

MM = 72.0 / 25.4
A3_W, A3_H = 420.0 * MM, 297.0 * MM
A3_ASPECT = A3_W / A3_H
PX_PER_PAGE = 4500  # ~272 dpi at A3 width
MAX_RASTER_WIDTH = 50000  # must match render_emf_long.ps1 -Width upper bound
MIN_PX_PER_PAGE = 500
MAX_PIXELS = 130_000_000  # guard against >~390 MB 24bpp bitmap / GDI+ OOM
import math


def _pages_arg(v: str):
    if str(v).strip().lower() == "auto":
        return "auto"
    n = int(v)
    if n < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return n


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def emf_info(emf: Path) -> dict:
    """Return pixel bounds/aspect from the EMF header."""
    with open(emf, "rb") as f:
        head = f.read(88)
    if len(head) < 88:
        raise RuntimeError(f"EMF too small / invalid: {emf}")
    etype, _nbytes = struct.unpack_from("<II", head, 0)
    if etype != 1:
        raise RuntimeError(f"Not an EMF file (type={etype}): {emf}")
    l, t, r, b = struct.unpack_from("<iiii", head, 8)
    fl, ft, fr, fb = struct.unpack_from("<iiii", head, 24)
    w, h = abs(r - l), abs(b - t)
    if w <= 0 or h <= 0:
        w, h = abs(fr - fl), abs(fb - ft)
    if w <= 0 or h <= 0:
        raise RuntimeError(f"EMF has zero size: {emf}")
    return {"bounds_px": [l, t, r, b], "width": w, "height": h,
            "aspect": w / h, "frame_001mm": [fl, ft, fr, fb]}


def render_emf_long(emf: Path, png: Path, width: int) -> None:
    script = Path(__file__).with_name("render_emf_long.ps1")
    if not script.exists():
        raise FileNotFoundError(f"Missing renderer script: {script}")
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        raise RuntimeError("PowerShell was not found on PATH (required for EMF rendering).")
    _ensure_parent(png)
    cmd = [exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
           "-Emf", str(emf), "-OutPng", str(png), "-Width", str(width)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        lines = [x.strip() for x in ((proc.stderr or "") + "\n" + (proc.stdout or "")).splitlines() if x.strip()]
        if lines:
            keep = [x for x in lines if any(k in x for k in ("Exception", "错误", "内存", "OutOfMemory", "Width", "EMF source", "无法", "拒绝"))]
            detail = " | ".join((keep or lines)[-3:])
        else:
            detail = f"exit={proc.returncode}"
        raise RuntimeError(f"EMF rendering failed (--width {width}px): {detail}")
    if not png.exists() or png.stat().st_size < 5000:
        raise RuntimeError(f"EMF render failed or produced an empty file: {png}")


def _smart_cuts(im, pages: int) -> list[int]:
    """Return page cut x-positions, snapping each cut to a low-ink column.

    The search window is +/-2% of one page width; if no better column exists
    the equal-width position is kept.  This keeps cuts away from dense work
    arrows/labels while preserving equal-width page geometry.
    """
    from PIL import Image

    W = im.width
    if pages <= 1:
        return [0, W]
    # Column ink profile via C-level downscale (average ink per column).
    bw = im.convert("L").point(lambda p: 255 if p < 245 else 0)
    col = [float(v) for v in bw.resize((W, 1), Image.Resampling.BOX).tobytes()]
    # Sliding-window score: penalise cutting near/inside text or arrows, not
    # just between two characters of the same label.
    prefix = [0.0] * (W + 1)
    for i, v in enumerate(col):
        prefix[i + 1] = prefix[i] + v

    def window_score(x: int, r: int) -> float:
        a, b = max(0, x - r), min(W, x + r + 1)
        return prefix[b] - prefix[a]

    cuts = [0]
    page_w = W / pages
    win = max(12, int(page_w * 0.02))
    radius = max(8, int(page_w * 0.005))  # bridge gaps between chars of a label
    min_gap = max(64, int(page_w * 0.5))
    for i in range(1, pages):
        target = round(i * page_w)
        lo = max(cuts[-1] + min_gap, target - win)
        hi = min(W - (pages - i) * min_gap, target + win)
        if lo > hi:
            x = target
        else:
            x = min(range(lo, hi + 1), key=lambda k: (window_score(k, radius), abs(k - target)))
        cuts.append(int(x))
    cuts.append(W)
    return cuts


def _raster_pages(long_png: Path, out_pdf: Path, pages: int, work_dir: Path,
                  margin_mm: float) -> list[int]:
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None

    im = Image.open(long_png).convert("RGB")
    W, H = im.size
    if W < pages * MIN_PX_PER_PAGE:
        raise RuntimeError(
            f"Long PNG is too narrow ({W}px) for {pages} pages "
            f"(need >= {pages * MIN_PX_PER_PAGE}px); increase --width or reduce --pages."
        )
    cuts = _smart_cuts(im, pages)
    slices = work_dir / "slices"
    slices.mkdir(parents=True, exist_ok=True)

    doc = fitz.open()
    for i in range(pages):
        x0, x1 = cuts[i], cuts[i + 1]
        crop = im.crop((x0, 0, x1, H))
        img_path = slices / f"page_{i + 1:02d}.png"
        crop.save(img_path, optimize=False)
        page = doc.new_page(width=A3_W, height=A3_H)
        m = max(0.0, margin_mm) * MM
        avail_w, avail_h = A3_W - 2 * m, A3_H - 2 * m
        scale = min(avail_w / crop.width, avail_h / crop.height)
        draw_w, draw_h = crop.width * scale, crop.height * scale
        x = (A3_W - draw_w) / 2
        y = (A3_H - draw_h) / 2
        page.insert_image(fitz.Rect(x, y, x + draw_w, y + draw_h), filename=str(img_path))
    doc.set_metadata({
        "title": out_pdf.stem,
        "creator": "menglong-a3-network-diagram skill (EMF exported by PertWin)",
        "producer": "PyMuPDF",
        "subject": "A3 landscape tiled network diagram (Menglong EMF)",
    })
    _ensure_parent(out_pdf)
    doc.save(str(out_pdf), garbage=4, deflate=True)
    doc.close()
    im.close()
    shutil.rmtree(slices, ignore_errors=True)
    print(f"[OK] raster A3 PDF: {out_pdf}  pages={pages}  page={A3_W:.2f}x{A3_H:.2f}pt  cuts={cuts}")
    return cuts


def make_long_pdf(pages_pdf: Path, long_out: Path) -> None:
    src = fitz.open(str(pages_pdf))
    n = src.page_count
    ph, pw = src[0].rect.height, src[0].rect.width
    out = fitz.open()
    page = out.new_page(width=pw * n, height=ph)
    for i in range(n):
        page.show_pdf_page(fitz.Rect(i * pw, 0, (i + 1) * pw, ph), src, i)
    out.set_metadata({"title": long_out.stem, "creator": "menglong-a3-network-diagram skill",
                      "producer": "PyMuPDF", "subject": "Single long-page version"})
    _ensure_parent(long_out)
    out.save(str(long_out), garbage=4, deflate=True)
    out.close()
    src.close()
    print(f"[OK] long-page PDF: {long_out}  {n} pages stitched horizontally")


def write_preview(pages_pdf: Path, preview_jpg: Path, max_width: int = 5000) -> None:
    src = fitz.open(str(pages_pdf))
    n = src.page_count
    ph, pw = src[0].rect.height, src[0].rect.width
    tmp = preview_jpg.with_suffix(".tmp.pdf")
    out = fitz.open()
    page = out.new_page(width=pw * n, height=ph)
    for i in range(n):
        page.show_pdf_page(fitz.Rect(i * pw, 0, (i + 1) * pw, ph), src, i)
    out.save(str(tmp))
    out.close()
    src.close()
    d = fitz.open(str(tmp))
    pg = d[0]
    zoom = max_width / pg.rect.width
    pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    _ensure_parent(preview_jpg)
    pix.save(str(preview_jpg))
    d.close()
    tmp.unlink(missing_ok=True)
    print(f"[OK] preview JPG: {preview_jpg}  {pix.width}x{pix.height}")


def write_first_preview(pages_pdf: Path, png_path: Path, dpi: int = 110) -> None:
    d = fitz.open(str(pages_pdf))
    zoom = dpi / 72.0
    pix = d[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    _ensure_parent(png_path)
    pix.save(str(png_path))
    d.close()
    print(f"[OK] first-page preview: {png_path}  {pix.width}x{pix.height}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--emf", type=Path, required=True, help="EMF exported by Menglong via '存为EMF文件' (Save as EMF)")
    ap.add_argument("--out", type=Path, required=True, help="Output A3 PDF path")
    ap.add_argument("--pages", type=_pages_arg, default="auto",
                    help="Number of A3 landscape pages, or 'auto' (default: from EMF aspect ratio)")
    ap.add_argument("--width", type=int, default=0,
                    help="Raster long-image width in px (default: min(4500*pages, 50000, area cap), allowed 4000..50000)")
    ap.add_argument("--margin-mm", type=float, default=10.0, help="Page margin in mm (default 10)")
    ap.add_argument("--work-dir", type=Path, default=None, help="Intermediate directory")
    ap.add_argument("--preview", type=Path, default=None, help="Overview JPEG path")
    ap.add_argument("--first-preview", type=Path, default=None, help="First-page PNG path")
    ap.add_argument("--long-out", type=Path, default=None, help="Single long-page PDF path")
    ap.add_argument("--report", type=Path, default=None, help="JSON report path")
    args = ap.parse_args(argv)

    emf = args.emf.resolve()
    if not emf.is_file():
        raise FileNotFoundError(emf)
    out = args.out.resolve()
    work = (args.work_dir or out.with_name(out.stem + "_intermediate")).resolve()
    work.mkdir(parents=True, exist_ok=True)

    ei = emf_info(emf)
    pages = max(1, int(round(ei["aspect"] / A3_ASPECT))) if args.pages == "auto" else int(args.pages)
    aspect = ei["aspect"]
    area_cap = int(math.sqrt(MAX_PIXELS * aspect))
    if args.width and args.width > 0:
        width = args.width
    else:
        width = min(PX_PER_PAGE * pages, MAX_RASTER_WIDTH, area_cap)
    if width < 4000 or width > MAX_RASTER_WIDTH:
        raise RuntimeError(
            f"--width {width}px is outside the allowed range 4000..{MAX_RASTER_WIDTH}px; "
            f"current pages={pages}; use the automatic default width or specify a value between 4000 and {MAX_RASTER_WIDTH}."
        )
    if width < pages * MIN_PX_PER_PAGE:
        raise RuntimeError(
            f"Width {width}px is too small for {pages} pages (at least {MIN_PX_PER_PAGE}px per page, {pages * MIN_PX_PER_PAGE}px required); "
            "reduce --pages (or use --pages auto) or increase --width."
        )
    est_h = max(1, int(round(ei["height"] / ei["width"] * width)))
    if width * est_h > MAX_PIXELS:
        raise RuntimeError(
            f"Raster size {width}x{est_h} is too large (about {width * est_h / 1e6:.0f} megapixels, limit {MAX_PIXELS / 1e6:.0f}); "
            "reduce --pages or lower --width."
        )
    print(f"[info] EMF {ei['width']}x{ei['height']} aspect={ei['aspect']:.3f} -> {pages} A3 page(s), width={width}px")
    long_png = work / "network_long.png"
    render_emf_long(emf, long_png, width)
    cuts = _raster_pages(long_png, out, pages, work, args.margin_mm)
    long_png.unlink(missing_ok=True)

    info = {"output": str(out), "source": str(emf), "emf": ei, "pages": pages,
            "width_px": width, "margin_mm": args.margin_mm, "cuts_px": cuts}
    if args.long_out:
        make_long_pdf(out, args.long_out.resolve())
        info["long_pdf"] = str(args.long_out.resolve())
    if args.preview:
        write_preview(out, args.preview.resolve())
        info["preview"] = str(args.preview.resolve())
    if args.first_preview:
        write_first_preview(out, args.first_preview.resolve())
        info["first_preview"] = str(args.first_preview.resolve())
    d = fitz.open(str(out))
    info["page_size_pt"] = [round(d[0].rect.width, 2), round(d[0].rect.height, 2)]
    d.close()
    if work.exists() and not list(work.iterdir()):
        work.rmdir()
    if args.report:
        _ensure_parent(args.report.resolve())
        args.report.resolve().write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[DONE] " + json.dumps(info, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        raise SystemExit(main())
    except Exception as e:  # noqa: BLE001
        print(f"[ERROR] {e}", file=sys.stderr)
        raise SystemExit(1)
