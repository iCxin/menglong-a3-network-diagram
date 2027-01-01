# Menglong A3 Time-Scaled Network Diagram (Basic Template Edition)

This Skill helps you build a Menglong PERT time-scaled network diagram **from scratch** and export it to A3 landscape PDF pages, a long-page PDF, previews, and an EMF source file using real Menglong software.

**No prebuilt projects, finished network diagrams, reports, workbooks, or other completed deliverables are bundled.** Only two basic templates are included:

| File | Description |
|---|---|
| `assets/template.pet` | Blank `.pet` template: 33,831 bytes, SHA-256 `e31046a177aae2096efabf0f965cb79acedfb3c3d5602842d90e605f1e25b595`. Opens as a blank white canvas with 0 activities; after adding the first activity, the drawing frame, red title, title block, and time scale appear. Start date 2030-01-01; placeholders `某某/学号（待填）/待填写`; includes four resource definitions (earthwork, concrete/mortar, formwork, rebar). |
| `assets/reference/reference_project.pet` | Minimal one-activity starter template (`施工准备`, 10 days, 2030-01-01 to 2030-01-10), useful as a starting point or for verifying that the launch/export/pagination pipeline works on your machine. |

## Quick Start

```powershell
# 1) Install dependencies (first run only)
python -m pip install -r requirements.txt

# 2) Copy a basic template to your work file and draw in Menglong
Copy-Item "assets/template.pet" "work/filled.pet"
python -X utf8 scripts/launch_menglong.py --pet "work/filled.pet" --json
# Or start from the one-activity starter:
# Copy-Item "assets/reference/reference_project.pet" "work/filled.pet"

# 3) After drawing and saving in Menglong, export A3 deliverables in one command
python -X utf8 scripts/run_pipeline.py --pet "work/filled.pet" --out-dir "out/final" --pages auto --json

# Optional: verify the pipeline with the one-activity starter (1 page)
python -X utf8 scripts/run_pipeline.py --pet "assets/reference/reference_project.pet" --out-dir "out/ref_check" --pages 1 --json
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
│   ├── template.pet                   # Blank template (2030-01-01, 0 activities)
│   └── reference/
│       └── reference_project.pet      # Minimal one-activity starter template (10 days)
└── scripts/
    ├── launch_menglong.py             # Launch PertWin (with in-memory compatibility patch and cleanup on failure)
    ├── frida_patch_pert.js            # MrUse.dll in-memory compatibility patch script
    ├── export_emf.py                  # Automates "存为EMF文件" (Save as EMF)
    ├── render_emf_long.ps1            # EMF → high-resolution long PNG
    ├── build_a3_pdf.py                # EMF → A3 PDF/long-page PDF/previews (smart slicing)
    └── run_pipeline.py                # .pet → EMF → A3 deliverables
```
