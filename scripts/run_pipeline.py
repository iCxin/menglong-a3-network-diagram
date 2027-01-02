#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Menglong .pet -> EMF (exported by PertWin) -> A3 PDF/long-page PDF/previews.

The network diagram is always drawn and exported by the real Menglong
software. This script only automates opening the .pet, the "存为EMF文件"
(Save as EMF) dialog, and the final A3 pagination.

Typical use (Windows with Menglong installed):
    python run_pipeline.py --pet "work/filled.pet" --out-dir "out/demo"

If you exported the EMF manually in Menglong (文件 -> 存为EMF文件 / File -> Save as EMF), use:
    python run_pipeline.py --emf "out/demo/menglong.emf" --out-dir "out/demo"

Outputs in --out-dir:
    <stem>_A3_<N>页.pdf    N A3 landscape pages (N auto from EMF aspect, or --pages)
    <stem>_长图.pdf        single long-page PDF
    <stem>_预览.jpg        overview preview
    <stem>_首页预览.png    first-page preview
    menglong.emf          exported by PertWin when --pet is used
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _env() -> dict:
    env = dict(os.environ)
    env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    return env


def _run(cmd: list[str], capture: bool = False) -> subprocess.CompletedProcess:
    print("[cmd] " + " ".join(f'"{c}"' if " " in c else c for c in cmd), flush=True)
    return subprocess.run(cmd, env=_env(), text=True, encoding="utf-8", errors="replace", capture_output=capture)


def _last_json(text: str) -> dict | None:
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                pass
    return None


def _terminate(pid: int | None) -> None:
    if not pid:
        return
    try:
        import psutil
        p = psutil.Process(pid)
        if p.is_running() and (p.name() or "").lower() == "pertwin.exe":
            p.terminate()
            try:
                p.wait(5)
            except psutil.TimeoutExpired:
                p.kill()
            print(f"[close] Closed Menglong process pid={pid}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] Failed to close pid={pid}: {e}", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--pet", type=Path, help="Menglong .pet: launch PertWin, export EMF, paginate")
    src.add_argument("--emf", type=Path, help="EMF already exported manually by Menglong: only paginate")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--stem", default="时标网络图", help="Output file stem (default: 时标网络图)")
    ap.add_argument("--pages", default="auto", help="A3 page count, or auto (default: auto from EMF aspect)")
    ap.add_argument("--width", type=int, default=0, help="Raster width in px (default: min(4500*pages, 50000), allowed 4000..50000)")
    ap.add_argument("--exe", default=None, help="Path to PertWin.exe")
    ap.add_argument("--no-patch", action="store_true", help="Launch without the MrUse.dll compatibility patch")
    ap.add_argument("--keep-open", action="store_true", help="Leave the launched Menglong process open")
    ap.add_argument("--launch-wait", type=float, default=3.0)
    ap.add_argument("--export-timeout", type=float, default=20.0)
    ap.add_argument("--json", action="store_true", help="Print machine-readable result on the last line")
    args = ap.parse_args(argv)

    out_dir: Path = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    emf: Path | None = None
    pid: int | None = None

    if args.pet:
        pet = args.pet.resolve()
        if not pet.is_file():
            raise FileNotFoundError(pet)
        emf = out_dir / "menglong.emf"
        launch_cmd = [sys.executable, "-X", "utf8", str(HERE / "launch_menglong.py"),
                      "--pet", str(pet), "--wait", str(args.launch_wait), "--json"]
        if args.exe:
            launch_cmd += ["--exe", args.exe]
        if args.no_patch:
            launch_cmd.append("--no-patch")
        lp = _run(launch_cmd, capture=True)
        print((lp.stdout or "").rstrip(), flush=True)
        if lp.stderr:
            print(lp.stderr.rstrip(), flush=True)
        lj = _last_json(lp.stdout or "")
        pid = (lj or {}).get("pid")
        hwnd = (lj or {}).get("main_hwnd")
        try:
            if not lj or not hwnd:
                if lj and lj.get("message"):
                    raise RuntimeError(lj["message"])
                raise RuntimeError("Menglong did not start properly (no visible PERT main window).")
            exp_cmd = [sys.executable, "-X", "utf8", str(HERE / "export_emf.py"),
                       "--out", str(emf), "--overwrite", "--hwnd", str(hwnd),
                       "--timeout", str(args.export_timeout), "--json"]
            ep = _run(exp_cmd, capture=True)
            print((ep.stdout or "").rstrip(), flush=True)
            if ep.stderr:
                print(ep.stderr.rstrip(), flush=True)
            if ep.returncode != 0 or not emf.is_file():
                raise RuntimeError("EMF export failed. Make sure the .pet is saved in Menglong, no modal dialog is blocking the window, and the window is visible.")
        finally:
            if not args.keep_open:
                _terminate(pid)
    else:
        emf = args.emf.resolve()
        if not emf.is_file():
            raise FileNotFoundError(emf)

    build_tmp = out_dir / "_build_pages.tmp.pdf"
    long_pdf = out_dir / f"{args.stem}_长图.pdf"
    preview = out_dir / f"{args.stem}_预览.jpg"
    first_preview = out_dir / f"{args.stem}_首页预览.png"
    report = out_dir / "_build_report.json"
    build_cmd = [sys.executable, "-X", "utf8", str(HERE / "build_a3_pdf.py"),
                 "--emf", str(emf), "--out", str(build_tmp), "--pages", str(args.pages),
                 "--long-out", str(long_pdf), "--preview", str(preview),
                 "--first-preview", str(first_preview), "--report", str(report)]
    if args.width:
        build_cmd += ["--width", str(args.width)]
    bp = _run(build_cmd)
    if bp.returncode != 0 or not build_tmp.is_file():
        raise RuntimeError("Failed to build the paginated PDF (see the [ERROR] messages above).")

    binfo = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
    n_pages = int(binfo.get("pages") or 1)
    pages_pdf = out_dir / f"{args.stem}_A3_{n_pages}页.pdf"
    if pages_pdf.exists():
        pages_pdf.unlink()
    build_tmp.replace(pages_pdf)
    report.unlink(missing_ok=True)

    result = {
        "ok": True, "pages_pdf": str(pages_pdf), "long_pdf": str(long_pdf),
        "preview": str(preview), "first_preview": str(first_preview),
        "emf": str(emf), "pages": n_pages, "stem": args.stem, "out_dir": str(out_dir),
    }
    print("\n[OK] Done. Output files:")
    for p in (pages_pdf, long_pdf, preview, first_preview, emf):
        if p.is_file():
            print(f"  - {p}  ({p.stat().st_size:,} bytes)")
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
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
