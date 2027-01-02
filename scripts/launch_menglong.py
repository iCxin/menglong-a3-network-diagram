#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Launch Menglong PERT on Windows (optionally apply the in-memory patch).

On the verified Menglong (梦龙) PERT build, the application crashes on startup on some
machines. Two in-memory byte patches in MrUse.dll avoid the crash. The patch
is applied only in the new process memory, never to the DLL on disk, and only
after checking the original bytes at both offsets. If Frida attach/script
loading fails, the suspended process is terminated instead of being leaked.
On this build `--no-patch` may crash at startup in MrUse.Dll; the in-memory
patch is therefore required on affected machines (it is not a disk crack).

Executable lookup order (no machine-specific path required):
  1. --exe
  2. MENGLONG_EXE environment variable
  3. "menglong_exe" in <skill>/config.json
  4. Windows uninstall registry entries matching 梦龙 / Menglong / Pert (vendor name variants)
  5. PATH, Program Files and other drive roots (shallow search)

Example:
    python launch_menglong.py --pet "work\\network.pet"
    python launch_menglong.py --pet "work\\network.pet" --exe "<Menglong install dir>\\PertWin.exe"
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import string
import subprocess
import sys
import time
from pathlib import Path

CREATE_SUSPENDED = 0x00000004
CREATE_NEW_CONSOLE = 0x00000010


class STARTUPINFOA(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong), ("lpReserved", ctypes.c_char_p), ("lpDesktop", ctypes.c_char_p),
        ("lpTitle", ctypes.c_char_p), ("dwX", ctypes.c_ulong), ("dwY", ctypes.c_ulong),
        ("dwXSize", ctypes.c_ulong), ("dwYSize", ctypes.c_ulong),
        ("dwXCountChars", ctypes.c_ulong), ("dwYCountChars", ctypes.c_ulong),
        ("dwFillAttribute", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
        ("wShowWindow", ctypes.c_ushort), ("cbReserved2", ctypes.c_ushort),
        ("lpReserved2", ctypes.c_void_p), ("hStdInput", ctypes.c_void_p),
        ("hStdOutput", ctypes.c_void_p), ("hStdError", ctypes.c_void_p),
    ]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("hProcess", ctypes.c_void_p), ("hThread", ctypes.c_void_p),
        ("dwProcessId", ctypes.c_ulong), ("dwThreadId", ctypes.c_ulong),
    ]


def _config_path() -> Path:
    return Path(__file__).resolve().parent.parent / "config.json"


def _is_exe(path: object) -> bool:
    try:
        return bool(path) and Path(str(path)).is_file()
    except OSError:
        return False


def _registry_candidates() -> list[str]:
    if os.name != "nt":
        return []
    try:
        import winreg
    except ImportError:
        return []
    out: list[str] = []
    views = [winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY]
    hives = [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]
    sub = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in hives:
        for view in views:
            try:
                root = winreg.OpenKey(hive, sub, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with root:
                i = 0
                while True:
                    try:
                        name = winreg.EnumKey(root, i)
                    except OSError:
                        break
                    i += 1
                    try:
                        with winreg.OpenKey(root, name, 0, winreg.KEY_READ | view) as k:
                            def q(v: str) -> str:
                                try:
                                    return str(winreg.QueryValueEx(k, v)[0])
                                except OSError:
                                    return ""
                            label = (q("DisplayName") + " " + q("Publisher")).lower()
                            if not any(w in label for w in ("梦龙", "menglong", "pert")):
                                continue
                            loc = q("InstallLocation")
                            icon = q("DisplayIcon").split(",")[0].strip('"')
                            for cand in (Path(loc) / "PertWin.exe" if loc else None,
                                         Path(icon) if icon else None):
                                if cand and cand.name.lower() == "pertwin.exe" and _is_exe(cand):
                                    out.append(str(cand))
                    except OSError:
                        continue
    return out


def _shallow_search() -> list[str]:
    """Breadth-first search at depth <= 2 from common roots / drive roots."""
    roots: list[Path] = []
    for env in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "LOCALAPPDATA"):
        val = os.environ.get(env)
        if val and Path(val).is_dir():
            roots.append(Path(val))
    if os.name == "nt":
        for letter in string.ascii_uppercase:
            p = Path(f"{letter}:\\")
            if p.is_dir():
                roots.append(p)
    seen: set[str] = set()
    skip = {"windows", "$recycle.bin", "system volume information", "programdata",
            "users", "msocache", "recovery", "perflogs", "documents and settings"}
    found: list[str] = []
    for root in roots:
        queue: list[tuple[Path, int]] = [(root, 0)]
        while queue:
            d, depth = queue.pop(0)
            key = str(d).lower()
            if key in seen:
                continue
            seen.add(key)
            try:
                entries = list(os.scandir(d))
            except OSError:
                continue
            for e in entries:
                try:
                    if e.is_file() and e.name.lower() == "pertwin.exe":
                        found.append(str(Path(e.path).resolve()))
                    elif e.is_dir() and depth < 2 and e.name.lower() not in skip:
                        # Do not follow junctions / symlinks (avoids cycles).
                        if not (e.stat(follow_symlinks=False).st_file_attributes & 0x400):
                            queue.append((Path(e.path), depth + 1))
                except OSError:
                    continue
    return found


def find_exe(explicit: str | None) -> str:
    candidates: list[object] = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("MENGLONG_EXE"):
        candidates.append(os.environ["MENGLONG_EXE"])
    cfg = _config_path()
    if cfg.exists():
        try:
            candidates.append(json.loads(cfg.read_text(encoding="utf-8")).get("menglong_exe"))
        except Exception:
            pass
    candidates.append(shutil.which("PertWin.exe"))
    candidates.extend(_registry_candidates())
    for c in candidates:
        if _is_exe(c):
            return str(Path(str(c)).resolve())
    found = _shallow_search()
    if found:
        # Prefer a path containing the vendor name (梦龙 or menglong), otherwise take the first.
        found.sort(key=lambda s: (0 if ("梦龙" in s or "menglong" in s.lower()) else 1, len(s)))
        return found[0]
    raise FileNotFoundError(
        "Menglong PERT (PertWin.exe) was not found on this computer. "
        "Please install Menglong network planning software (梦龙网络计划/PERT) first; "
        "if it is already installed, pass --exe \"<install dir>\\PertWin.exe\", set MENGLONG_EXE, "
        "or create config.json with {\"menglong_exe\": \"...\"} in the skill root."
    )


def visible_windows(pid: int) -> list[tuple[int, str, str]]:
    if os.name != "nt":
        return []
    import win32gui
    import win32process

    out: list[tuple[int, str, str]] = []

    def cb(hwnd, _):
        _, wp = win32process.GetWindowThreadProcessId(hwnd)
        if wp == pid and win32gui.IsWindowVisible(hwnd):
            out.append((int(hwnd), win32gui.GetClassName(hwnd), win32gui.GetWindowText(hwnd)))

    win32gui.EnumWindows(cb, None)
    return out


def launch_patched(exe: str, pet: str | None, wait: float, js_path: Path) -> int:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    si = STARTUPINFOA()
    si.cb = ctypes.sizeof(si)
    pi = PROCESS_INFORMATION()
    cmdline = f'"{exe}"' + (f' "{pet}"' if pet else "")
    cmd = ctypes.create_unicode_buffer(cmdline)
    ok = k32.CreateProcessW(
        None, cmd, None, None, False, CREATE_SUSPENDED | CREATE_NEW_CONSOLE,
        None, os.path.dirname(exe), ctypes.byref(si), ctypes.byref(pi),
    )
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    pid = int(pi.dwProcessId)
    print(f"[launch] created suspended pid={pid}", flush=True)
    try:
        try:
            import frida
        except ImportError as e:
            raise RuntimeError(
                "The frida dependency is missing, so the startup compatibility patch cannot be applied. "
                "Run `python -m pip install -r requirements.txt` first; "
                "if this machine can start without the patch, use --no-patch instead."
            ) from e

        session = frida.attach(pid)
        src = js_path.read_text(encoding="utf-8")
        script = session.create_script(src)

        def on_msg(m, _d):
            if m.get("type") == "log":
                print("[patch]", m.get("payload"), flush=True)
            elif m.get("type") == "error":
                print("[patch][error]", m.get("description"), flush=True)

        script.on("message", on_msg)
        script.load()
        time.sleep(0.4)
        print(f"[launch] ResumeThread -> {k32.ResumeThread(pi.hThread)}", flush=True)
    except Exception:
        # Never leave a CREATE_SUSPENDED process behind when attach/patch fails.
        try:
            k32.TerminateProcess(ctypes.c_void_p(pi.hProcess), 1)
            print(f"[launch] aborted; terminated suspended pid={pid}", flush=True)
        except Exception:
            pass
        raise
    time.sleep(wait)
    return pid


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pet", type=Path, help="Project .pet file to open")
    ap.add_argument("--exe", default=None, help="Path to PertWin.exe")
    ap.add_argument("--check", action="store_true", help="Only check whether Menglong (PertWin.exe) is installed/found, then exit")
    ap.add_argument("--no-patch", action="store_true", help="Do not apply the in-memory compatibility patch")
    ap.add_argument("--wait", type=float, default=3.0, help="Seconds to wait after resuming (default 3)")
    ap.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = ap.parse_args(argv)

    if args.check:
        try:
            found_exe = find_exe(args.exe)
        except FileNotFoundError as e:
            if args.json:
                print(json.dumps({"ok": False, "error": "menglong_not_found", "install_required": True,
                                  "message": str(e)}, ensure_ascii=False))
            else:
                print(f"[ERROR] {e}", flush=True)
            return 1
        if args.json:
            print(json.dumps({"ok": True, "exe": found_exe}, ensure_ascii=False))
        else:
            print(f"[OK] Menglong found: {found_exe}", flush=True)
        return 0

    try:
        exe = find_exe(args.exe)
    except FileNotFoundError as e:
        if args.json:
            print(json.dumps({"ok": False, "error": "menglong_not_found", "install_required": True,
                              "message": str(e)}, ensure_ascii=False))
        else:
            print(f"[ERROR] {e}", flush=True)
        return 1
    pet = str(args.pet.resolve()) if args.pet else None
    if pet and not Path(pet).exists():
        raise FileNotFoundError(pet)
    print(f"[launch] exe={exe}", flush=True)

    if args.no_patch:
        cmd = [exe] + ([pet] if pet else [])
        p = subprocess.Popen(cmd, cwd=os.path.dirname(exe))
        pid = p.pid
        time.sleep(args.wait)
        print(f"[launch] started pid={pid} without patch", flush=True)
    else:
        if os.name != "nt":
            raise RuntimeError("The patched launcher requires Windows.")
        pid = launch_patched(exe, pet, args.wait, Path(__file__).with_name("frida_patch_pert.js"))

    def pick_main(wins: list[tuple[int, str, str]]):
        mw = next((w for w in wins if w[1].startswith("Afx") and "PERT" in w[2]), None)
        if mw is None and wins:
            mw = wins[0]
        return mw

    wins = visible_windows(pid)
    main_w = pick_main(wins)
    if main_w is None:
        # Slow machines / dialogs may need a few more seconds before the frame shows.
        deadline = time.time() + 6.0
        while time.time() < deadline:
            time.sleep(0.25)
            wins = visible_windows(pid)
            main_w = pick_main(wins)
            if main_w is not None:
                break
    info = {
        "pid": pid, "exe": exe, "pet": pet,
        "windows": [{"hwnd": h, "class": c, "title": t} for h, c, t in wins],
        "main_hwnd": main_w[0] if main_w else None,
    }
    if args.json:
        print(json.dumps(info, ensure_ascii=False))
    else:
        print(f"[OK] pid={pid} main_hwnd={info['main_hwnd']}", flush=True)
        for h, c, t in wins:
            print(f"     window {h} {c} {t[:80]}", flush=True)
    if info["main_hwnd"] is None:
        print("[WARN] No visible main window yet. Check for a '#32770' dialog (e.g. '文件格式不正确' / invalid file format).", flush=True)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if os.name == "nt":
        rc = main()
        sys.stdout.flush()
        # Let frida's background threads die with the helper process.
        os._exit(rc)
    raise SystemExit(main())
