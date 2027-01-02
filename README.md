# Menglong A3 Time-Scaled Network Diagram (Basic Template Edition)

This Skill helps you build a Menglong PERT time-scaled network diagram **from scratch** and export it to A3 landscape PDF pages, a long-page PDF, previews, and an EMF source file using real Menglong software.

**No prebuilt projects, finished network diagrams, reports, workbooks, or other completed deliverables are bundled.** Only one basic starter template is included:

| File | Description |
|---|---|
| `assets/template.pet` | Minimal one-activity starter template: 35,798 bytes, SHA-256 `66add248da237ab11c2d7b0b01350abe9805cb5d480237cf84d26ea93ecfb320`. Starts from 2030-01-01 to 2030-01-10 with one activity (`施工准备`, 10 days). Edit or delete it, then add your own activities, logic, and resources in Menglong. Placeholders `某某/学号（待填）/待填写`; includes four resource definitions (earthwork, concrete/mortar, formwork, rebar). Useful as a starting point and for verifying that the launch/export/pagination pipeline works on your machine. |

## Before You Start

1. **Check that Menglong is installed.** Run:
   ```powershell
   python -X utf8 scripts/launch_menglong.py --check --json
   ```
   If it reports `{"ok": false, "error": "menglong_not_found", ...}`, stop and remind the user to install Menglong network planning software (梦龙网络计划/PERT) first; if it is already installed, ask for the installation path and pass it via `--exe`, `MENGLONG_EXE`, or `config.json`. Do not fabricate outputs.
2. **Collect missing required information before generating.** If the user has not provided any of the following, ask for it and wait for the reply (do not guess or use placeholders):
   - student ID (学号), name, class, college, supervisor, and other required title-block/cover fields;
   - course design task book / assignment (课程设计任务书);
   - project-related materials (工程相关材料): project overview, work breakdown/divisions, quantities, construction methods, duration/milestones, resource data, drawings/descriptions, required output formats;
   - whether to use the bundled one-activity template or a user-provided `.pet`/template.

## Quick Start

```powershell
# 0) Check Menglong installation (if missing, remind the user to install Menglong first)
python -X utf8 scripts/launch_menglong.py --check --json

# 1) Install dependencies (first run only)
python -m pip install -r requirements.txt

# 2) Copy the basic template to your work file and draw in Menglong
Copy-Item "assets/template.pet" "work/filled.pet"
python -X utf8 scripts/launch_menglong.py --pet "work/filled.pet" --json

# 3) After drawing and saving in Menglong, export A3 deliverables in one command
python -X utf8 scripts/run_pipeline.py --pet "work/filled.pet" --out-dir "out/final" --pages auto --json

# Optional: verify the pipeline directly with the bundled template (1 page)
python -X utf8 scripts/run_pipeline.py --pet "assets/template.pet" --out-dir "out/ref_check" --pages 1 --json
```

If you exported the EMF manually in Menglong (`文件 → 存为EMF文件` / File → Save as EMF), paginate it without relaunching Menglong:

```powershell
python -X utf8 scripts/run_pipeline.py --emf "out/final/menglong.emf" --out-dir "out/final" --pages auto --json
```

- `run_pipeline.py --pet` launches real Menglong, exports the EMF via "存为EMF文件", and builds the A3 PDF, long-page PDF, and previews.
- `--pages auto|1|N`: A3 page count (`auto` derives N from the EMF aspect ratio).
- `--width`: raster width in px (default `min(4500×pages, 50000, √(130 million × aspect))`, allowed 4000..50000).
- `--keep-open`: leave the launched Menglong process open; `--no-patch`: launch without the in-memory compatibility patch.

### Outputs

| File | Description |
|---|---|
| `<stem>_A3_<N>页.pdf` | N A3 landscape pages (1190.55×841.89 pt) cut from the Menglong EMF |
| `<stem>_长图.pdf` | Single long-page PDF with all pages stitched horizontally |
| `<stem>_预览.jpg` | Overview JPEG preview |
| `<stem>_首页预览.png` | First-page PNG preview |
| `menglong.emf` | EMF exported by PertWin when `--pet` is used |

## Key Usage Notes (Common Pitfalls)

- Activity codes must be integers (`1, 2, 3…`); put codes such as `A01, A02…` in the "外文名称" (foreign-language name) field. Entering them as activity codes triggers the "请输入整数" (Please enter an integer) dialog.
- Name/student ID/supervisor in the title block do not update with "项目属性" (Project Properties): in "修改" (Modify) mode, right-click the title-block text → "图注属性" (Title Block Properties). Start/end/total duration are calculated automatically from the project schedule. "设置→网络图属性→题栏内容" (Settings → Network Diagram Properties → Title Block Content) is only for fonts.
- After entering resources, add resource charts for the four resource types in "设置 → 资源表设置" (Settings → Resource Table Settings), then enable "显示 → 资源图显示 → 含资源曲线" (Display → Resource Chart Display → Include Resource Curves); otherwise no resource curves appear.
- Startup relies on Frida applying an in-process compatibility patch to `MrUse.dll` (without modifying the DLL on disk); on some machines `--no-patch` crashes at startup. This Menglong version occasionally crashes with `COMCTL32.dll`; save frequently and keep `.pet` backups.
- The paginated EMF PDF has no text layer; cut lines automatically choose low-ink columns within ±2% of a page width around the equal division. Preview the output to check labels near page boundaries.

## Directory

```text
menglong-a3-network-diagram/
├── SKILL.md / README.md / requirements.txt / config.example.json
├── assets/
│   └── template.pet                   # Minimal one-activity starter template (施工准备, 10 days, start 2030-01-01)
└── scripts/
    ├── launch_menglong.py             # Launch PertWin (with in-memory compatibility patch and cleanup on failure)
    ├── frida_patch_pert.js            # MrUse.dll in-memory compatibility patch script
    ├── export_emf.py                  # Automates "存为EMF文件" (Save as EMF)
    ├── render_emf_long.ps1            # EMF → high-resolution long PNG
    ├── build_a3_pdf.py                # EMF → A3 PDF/long-page PDF/previews (smart slicing)
    └── run_pipeline.py                # .pet → EMF → A3 deliverables
```
