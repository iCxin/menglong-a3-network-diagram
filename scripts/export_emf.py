#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Export the current Menglong network diagram as EMF via the application menu.

The menu command ID is looked up dynamically from the running window menu
(text containing "EMF", usually 3816 on the verified Menglong PERT build):
    "文件 -> 存为EMF文件" (File -> Save as EMF) -> type path -> 保存 (Save) -> (确认另存为 -> 是 / confirm overwrite -> Yes)

If the menu item cannot be found the verified ID 3816 is used as fallback.
It must run on the same Windows desktop where Menglong is open. Create the output
directory beforehand if it does not exist.

Example:
    python export_emf.py --out "work\\梦龙导出_网络图.emf" --overwrite --json
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
import time
from ctypes import wintypes
from pathlib import Path

if os.name != "nt":
    raise SystemExit("This script requires Windows (pywin32 + a running Menglong PERT window).")

import psutil
import win32con
import win32gui
import win32process

CMD_EXPORT_EMF = 3816


def find_emf_command_id(hwnd: int) -> tuple[int, bool]:
    """Look up the '存为EMF文件' (Save as EMF) menu command id on the live window menu.

    Returns (command_id, found_on_menu).  Falls back to CMD_EXPORT_EMF (3816,
    verified build) when the menu text cannot be located.
    """
    u = ctypes.windll.user32
    u.GetMenu.restype = wintypes.HMENU
    u.GetMenu.argtypes = [wintypes.HWND]
    u.GetSubMenu.restype = wintypes.HMENU
    u.GetSubMenu.argtypes = [wintypes.HMENU, ctypes.c_int]
    u.GetMenuItemCount.argtypes = [wintypes.HMENU]
    u.GetMenuItemCount.restype = ctypes.c_int
    u.GetMenuStringW.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.LPWSTR, ctypes.c_int, wintypes.UINT]
    u.GetMenuStringW.restype = ctypes.c_int
    u.GetMenuItemID.argtypes = [wintypes.HMENU, ctypes.c_int]
    u.GetMenuItemID.restype = wintypes.UINT

    def walk(hm) -> int | None:
        if not hm:
            return None
        for i in range(u.GetMenuItemCount(hm)):
            buf = ctypes.create_unicode_buffer(256)
            u.GetMenuStringW(hm, i, buf, 256, 0x0400)  # MF_BYPOSITION
            txt = buf.value
            sub = u.GetSubMenu(hm, i)
            if sub:
                got = walk(sub)
                if got:
                    return got
            if "EMF" in txt.upper():
                mid = int(u.GetMenuItemID(hm, i))
                if mid > 0:
                    return mid
        return None

    try:
        mid = walk(u.GetMenu(hwnd))
    except Exception:
        mid = None
    return (mid, True) if mid else (CMD_EXPORT_EMF, False)


def find_menglong() -> tuple[int, int, str]:
    wins: list[tuple[int, int, str]] = []

    def cb(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        try:
            p = psutil.Process(pid)
        except Exception:
            return
        if (p.name() or "").lower() != "pertwin.exe":
            return
        cls = win32gui.GetClassName(hwnd)
        title = win32gui.GetWindowText(hwnd)
        if cls.startswith("Afx") or "PERT" in title:
            wins.append((hwnd, pid, title))

    win32gui.EnumWindows(cb, None)
    # Prefer the real document frame (contains a .pet filename / PERT title)
    docs = [w for w in wins if "PERT" in w[2] and ("[" in w[2] or ".pet" in w[2].lower())]
    if not docs:
        docs = [w for w in wins if "PERT" in w[2]]
    if not docs:
        if len(wins) == 1:
            docs = wins
        else:
            raise RuntimeError("No running Menglong PERT main window found. Start it with launch_menglong.py first.")
    if len(docs) > 1:
        listing = "; ".join(f"hwnd={h} pid={p} title={t!r}" for h, p, t in docs)
        raise RuntimeError(f"Multiple Menglong windows found; pass --hwnd or --pid. {listing}")
    return docs[0]


def pid_windows(pid: int, win_cls: str = "#32770", title_part: str = "") -> list[int]:
    out: list[int] = []

    def cb(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        _, wp = win32process.GetWindowThreadProcessId(hwnd)
        if wp != pid:
            return
        if win32gui.GetClassName(hwnd) != win_cls:
            return
        if title_part and title_part not in win32gui.GetWindowText(hwnd):
            return
        out.append(hwnd)

    win32gui.EnumWindows(cb, None)
    return out


def children(hwnd: int) -> list[int]:
    out: list[int] = []
    win32gui.EnumChildWindows(hwnd, lambda c, _: out.append(c), None)
    return out


def wait_for(pred_fn, timeout: float, interval: float = 0.15):
    end = time.time() + timeout
    while time.time() < end:
        val = pred_fn()
        if val:
            return val
        time.sleep(interval)
    return None


def click_button(hwnd: int, keywords: tuple[str, ...]) -> bool:
    for c in children(hwnd):
        if win32gui.GetClassName(c) == "Button":
            txt = win32gui.GetWindowText(c).strip()
            if any(k in txt for k in keywords):
                win32gui.PostMessage(c, win32con.BM_CLICK, 0, 0)
                return True
    return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="Output .emf path")
    ap.add_argument("--hwnd", type=int, default=None, help="Menglong main window handle")
    ap.add_argument("--pid", type=int, default=None, help="Menglong process id (optional filter)")
    ap.add_argument("--overwrite", action="store_true", help="Allow replacing an existing EMF")
    ap.add_argument("--timeout", type=float, default=15.0, help="Dialog timeout seconds")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    out = args.out.resolve()
    if out.exists() and not args.overwrite:
        raise FileExistsError(f"{out} exists; pass --overwrite or choose another path")
    out.parent.mkdir(parents=True, exist_ok=True)

    if args.hwnd:
        hwnd = args.hwnd
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        title = win32gui.GetWindowText(hwnd)
    else:
        hwnd, pid, title = find_menglong()
    if args.pid:
        pid = args.pid

    t0 = time.time()
    old_mtime = out.stat().st_mtime if out.exists() else 0
    cmd_id, found = find_emf_command_id(hwnd)
    print(f"[export] main hwnd={hwnd} pid={pid} title={title!r} menu_cmd={cmd_id} ({'menu' if found else 'fallback'})", flush=True)
    win32gui.PostMessage(hwnd, win32con.WM_COMMAND, cmd_id, 0)

    def find_dialog():
        cands = pid_windows(pid, "#32770")
        # Prefer a dialog whose title mentions EMF; otherwise take any visible dialog.
        for h in cands:
            if "EMF" in win32gui.GetWindowText(h).upper():
                return h
        return cands[0] if cands else None

    dlg = wait_for(find_dialog, args.timeout)
    if not dlg:
        raise RuntimeError("No export dialog appeared. Is the network window active with a saved .pet?")
    print(f"[export] dialog hwnd={dlg} title={win32gui.GetWindowText(dlg)!r}", flush=True)

    edits, buttons = [], []
    for c in children(dlg):
        if not win32gui.IsWindowVisible(c):
            continue
        cls = win32gui.GetClassName(c)
        if cls == "Edit":
            edits.append(c)
        elif cls == "Button":
            buttons.append((c, win32gui.GetWindowText(c).strip()))
    if not edits:
        raise RuntimeError("Export dialog has no visible Edit control")
    save_btn = next((c for c, t in buttons if "保存" in t or "Save" in t), None)
    if not save_btn:
        raise RuntimeError("Export dialog has no visible Save button")

    win32gui.SendMessage(edits[0], win32con.WM_SETTEXT, 0, str(out))
    time.sleep(0.2)
    win32gui.PostMessage(save_btn, win32con.BM_CLICK, 0, 0)

    # Optional overwrite confirmation ("确认另存为" / confirm yes)
    confirmed = False
    def find_confirm():
        nonlocal confirmed
        for h in pid_windows(pid, "#32770"):
            if h == dlg:
                continue
            txt = win32gui.GetWindowText(h)
            if "确认" in txt or "另存为" in txt or "Confirm" in txt:
                return h
        return None

    conf = wait_for(find_confirm, 2.5)
    if conf:
        print(f"[export] overwrite confirm hwnd={conf} title={win32gui.GetWindowText(conf)!r}", flush=True)
        if click_button(conf, ("是", "Yes")):
            confirmed = True
        else:
            # Fallback: common Win32 confirmation IDs
            for cid in (win32con.IDYES, 6):
                try:
                    win32gui.SendMessage(conf, win32con.WM_COMMAND, cid, 0)
                    confirmed = True
                    break
                except Exception:
                    pass
        time.sleep(0.3)

    # Wait for the EMF to appear and finish writing.
    def file_done():
        if not out.exists():
            return False
        st = out.stat()
        if st.st_size < 10_000:
            return False
        if old_mtime and st.st_mtime <= old_mtime + 1e-6:
            # It may still be the old file; require an mtime bump.
            return False
        # Size stable for 0.6s
        time.sleep(0.6)
        return out.exists() and out.stat().st_size == st.st_size

    ok = wait_for(file_done, 40.0, 0.25)
    if not ok:
        raise RuntimeError(
            f"EMF was not written/updated within timeout: {out}. "
            "Check for an error dialog in Menglong (the project must be saved and have a valid layout)."
        )
    info = {"ok": True, "emf": str(out), "bytes": out.stat().st_size, "pid": pid, "hwnd": hwnd,
            "dialog": dlg, "confirmed_overwrite": confirmed, "elapsed_s": round(time.time() - t0, 2)}
    if args.json:
        print(json.dumps(info, ensure_ascii=False))
    else:
        print(f"[OK] EMF exported: {out} ({info['bytes']:,} bytes, {info['elapsed_s']}s)", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    raise SystemExit(main())
