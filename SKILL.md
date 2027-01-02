---
name: menglong-a3-network-diagram
description: Build a Menglong PERT time-scaled network diagram from a basic template (no prebuilt projects or completed deliverables are bundled) and export it to A3 landscape PDF pages, a single long-page PDF, preview images, and an EMF source file using real Menglong PertWin (梦龙网络计划软件). Use for tasks involving Menglong (梦龙) network diagrams, PERT, time-scaled network diagrams, A3 network drawings, EMF export, or A3 pagination. Before starting, verify Menglong is installed on the user's computer (remind the user to install it if missing) and ask the user for any missing required information (student ID, course design task book, project-related materials, etc.). Covers launching PertWin safely with an in-memory compatibility patch, drawing activities/logic/resources in the GUI, and automating EMF export and pagination.
---

# Menglong A3 Time-Scaled Network Diagram (Basic Template Edition)

## 1. Purpose and Included Templates

This Skill starts from **basic templates only**. It does **not** bundle any prebuilt course project, finished network diagram, report, workbook, or other completed deliverable. Users create their own construction schedule/network plan from scratch in real Menglong, then export it to A3 PDF pages and related outputs.

| Template | Description |
|---|---|
| `assets/template.pet` | Minimal one-activity starter template: 35,798 bytes, SHA-256 `66add248da237ab11c2d7b0b01350abe9805cb5d480237cf84d26ea93ecfb320`. Starts from 2030-01-01 to 2030-01-10 with one activity (`施工准备`, 10 days). Edit or delete this activity, then add your own activities, logic, and resources in Menglong. Title-block placeholders are `某某/学号（待填）/待填写`; keeps four resource definitions: earthwork (100 m³), concrete, mortar (100 m³), formwork (10 m²), rebar (t). Useful as a starting point and for verifying that the launch/export/pagination pipeline works on your machine. |

The diagram is always drawn and exported by the real Menglong software (梦龙网络计划软件, `PertWin.exe`). The scripts only launch PertWin, automate "存为EMF文件" (Save as EMF), rasterise the EMF, and paginate it into A3 pages.

## 2. Before You Start: Check Installation and Collect Required Information

### 2.1 Check whether Menglong is installed (mandatory)

- Before launching or exporting anything, check whether Menglong PERT (`PertWin.exe`) exists on the user's computer:
  ```powershell
  python -X utf8 scripts/launch_menglong.py --check --json
  ```
- If the result is `{"ok": false, "error": "menglong_not_found", ...}`, **stop and remind the user to install Menglong network planning software (梦龙网络计划/PERT) first** (or ask for its installation path, which can be passed via `--exe`, `MENGLONG_EXE`, or `config.json`). Do not fabricate a `.pet`, EMF, or A3 PDF, and do not claim the export succeeded.
- Suggested user-facing reminder (Chinese): `你的电脑上未检测到梦龙网络计划软件（PertWin.exe），请先安装梦龙 PERT 后再继续；如果已安装，请告诉我安装目录。`

### 2.2 Collect missing user information (mandatory)

- Before starting a course design or schedule task, check whether the user has provided the required information. If anything is missing, **ask the user for it and wait for the reply; do not guess, invent, or silently use placeholders**. Required information includes, but is not limited to:
  - student information: student ID (学号), name, class, college, supervisor, and any other fields required by the deliverable/title block;
  - the course design task book / assignment (课程设计任务书): design requirements, scope, required drawing/report content, A3 sheet requirements, grading or formatting rules;
  - project-related materials (工程相关材料): project name/overview, work breakdown/divisions, quantities, construction methods, duration/milestone requirements, resource/consumption data, drawings or descriptions, and required output formats;
  - whether to start from the bundled `assets/template.pet` (only a 1-activity starter) or from a user-provided `.pet`/template.
- If the user gives only a partial request (for example, "make a network diagram"), ask concise questions for the missing items before drawing or generating outputs.

## 3. Environment Requirements

- Windows 10/11 with interactive desktop; Menglong PERT installed (`D:\梦龙网络编制系统\PertWin.exe`; located automatically, or specify via `--exe`/`MENGLONG_EXE`/`config.json`); PowerShell 5.1+.
- Python 3.10+ and `requirements.txt`: `pymupdf`, `Pillow`, `psutil`, `pywin32`, `frida`.
- No Word installation and no additional Python packages are required.

## 4. Directory Structure

```text
menglong-a3-network-diagram/
├── SKILL.md
├── README.md
├── requirements.txt
├── config.example.json
├── assets/
│   └── template.pet                   # Minimal one-activity starter template (施工准备, 10 days, start 2030-01-01)
└── scripts/
    ├── launch_menglong.py             # Find and launch PertWin.exe (MrUse.dll in-memory compatibility patch + cleanup on failure)
    ├── frida_patch_pert.js            # In-memory compatibility patch script for MrUse.dll
    ├── export_emf.py                  # Automates Menglong's "存为EMF文件" (Save as EMF) dialog
    ├── render_emf_long.ps1            # EMF -> high-resolution long PNG (Windows GDI+)
    ├── build_a3_pdf.py                # EMF -> N-page A3 PDF + long-page PDF + previews (smart slicing)
    └── run_pipeline.py                # One command: .pet -> Menglong EMF export -> A3 deliverables
```

## 5. Quick Start

```powershell
# 0) Check Menglong installation (if missing, remind the user to install Menglong first)
python -X utf8 scripts/launch_menglong.py --check --json

# 1) Install dependencies (first run only)
python -m pip install -r requirements.txt

# 2) Copy the basic template to your work file and draw in Menglong
Copy-Item "assets/template.pet" "work/filled.pet"
python -X utf8 scripts/launch_menglong.py --pet "work/filled.pet" --json

# After drawing and saving in Menglong, export A3 deliverables in one command
python -X utf8 scripts/run_pipeline.py --pet "work/filled.pet" --out-dir "out/final" --pages auto --json

# Optional: verify the pipeline end-to-end directly with the bundled template (1 page)
python -X utf8 scripts/run_pipeline.py --pet "assets/template.pet" --out-dir "out/ref_check" --pages 1 --json
```

- `run_pipeline.py --pet` opens the `.pet` in real Menglong, exports the EMF, then builds the A3 PDF, long-page PDF, and previews.
- If you exported the EMF manually in Menglong (`文件 → 存为EMF文件` / File → Save as EMF), paginate it without relaunching Menglong:
  ```powershell
  python -X utf8 scripts/run_pipeline.py --emf "out/final/menglong.emf" --out-dir "out/final" --pages auto --json
  ```
- `--pages auto|1|N` controls the number of A3 landscape pages (`auto` derives N from the EMF aspect ratio); `--width` overrides the raster width within `4000..50000` px; `--keep-open` leaves Menglong open after exporting; `--no-patch` launches without the in-memory compatibility patch.
- Outputs in `--out-dir`: `<stem>_A3_<N>页.pdf` (A3 landscape pages), `<stem>_长图.pdf` (single long-page PDF), `<stem>_预览.jpg`, `<stem>_首页预览.png`, and `menglong.emf`.

## 6. Drawing in Menglong

### 6.1 Template Notes

- `assets/template.pet` starts with one activity (`施工准备`, 10 days, 2030-01-01 to 2030-01-10); the drawing frame, red title, title block, and time scale are already set up. Edit or delete that activity, then add your own activities, logic, and resources.
- The template keeps four resource definitions (earthwork/concrete/mortar/formwork/rebar) and title-block placeholders. Start date is 2030-01-01; change it in Project Properties for your own design.

### 6.2 Entering Activities, Logic, and Resources

1. Menu `编辑 → 项目属性` (Edit → Project Properties): fill in the Chinese project name, project start date (`YYYY-MM-DD`), etc. The Chinese project name updates the red drawing title, and the project start date updates the time scale and the title block's start/end dates. "计划编制者" (Planner) links to "班级" (Class) in the title block.
2. Use `编辑 → 添加工作状态` (Edit → Add Work State) or "添加" (Add) on the left, then drag in the blank area with the left mouse button to create an activity. Click "修改" (Modify) and double-click an activity to open the **Activity Information Card**:
   - Chinese name = activity name; the foreign-language name can hold the code `A01`;
   - **Activity code must be an integer** (entering `A01` triggers the message "请输入整数" (Please enter an integer));
   - Duration = calendar days.
3. Logic links: use "添加" (Add) to drag from an existing node/endpoint to a new activity to create a successor, or double-click an endpoint to insert a linked activity; use "网图检查" (Network Check) / recalculate. Solid red arrows are critical activities; blue wavy lines indicate float.
4. Resources: "修改" (Modify) and double-click an activity → "资源" (Resources) tab; expand the "资源定额库" (Resource Quota Library) and select the four resource types and enter quantities. Quantity conversion: earthwork/concrete ×100, formwork ×1000, rebar unchanged.
5. **Resource curves must be configured separately**: in `设置 → 资源表设置（资源图表设置）` (Settings → Resource Table Settings / Resource Chart Settings), add distribution/cumulative charts for earthwork/concrete, mortar, formwork, and rebar, then click "确定" (OK), and then enable `显示 → 资源图显示 → 含资源曲线` (Display → Resource Chart Display → Include Resource Curves). Simply toggling the display does not create the curves.
6. **Title-block information**: `项目属性` (Project Properties) does not update name/student ID/supervisor. In "修改" (Modify) mode on the left, **right-click the title-block text area → "图注属性"** (Title Block Properties) to edit college/class/name/student ID/supervisor/remarks/production information (start/end/total duration are calculated automatically from project properties; do not edit them manually). `设置 → 网络图属性 → 题栏内容` (Settings → Network Diagram Properties → Title Block Content) changes title-block fonts, not the text content.
7. `文件 → 存盘` (File → Save) saves the `.pet`. Save frequently and keep backups (this Menglong version occasionally crashes with `COMCTL32.dll` on Windows 11).

## 7. Export and Pagination Script Notes

- `launch_menglong.py`: finds and launches `PertWin.exe`. Run it with `--check` first to verify that Menglong is installed (prints JSON with `ok`, or `menglong_not_found` plus an installation reminder if missing). On some machines this Menglong version crashes on startup in `MrUse.Dll` (`0xc0000005`/`0xc000041d` observed locally with `--no-patch`). The script uses Frida to apply two byte patches in the memory of the newly created suspended process (first verifying the original bytes `7c 60 8b 55`/`75 09 c7 45`, then writing `eb 60`/`90 90`); it never modifies the DLL on disk. If Frida is missing or attaching fails, the suspended process is terminated with no leftovers.
- `export_emf.py`: dynamically reads the menu item containing `EMF` from the main window menu (`文件 → 存为EMF文件`, usually `3816` on the verified build, with `3816` as fallback), fills in the save path automatically, and handles the overwrite confirmation.
- `build_a3_pdf.py` + `render_emf_long.ps1`: GDI+ renders the long PNG. Page count `N=max(1, round(aspect/(1190.55/841.89)))`. Default raster width `min(4500×pages, 50000, √(130 million × aspect)) px`, capped automatically; cut lines are chosen within ±2% of a page width around the equal division by sliding window to minimise ink (`cuts_px` is recorded in `_build_report.json` and the output log). Previewing to check labels that cross page boundaries is recommended.
- Outputs: `<stem>_A3_<N>页.pdf`, `<stem>_长图.pdf` (single page, width=N×1190.55 pt), `<stem>_预览.jpg`, `<stem>_首页预览.png`, `menglong.emf`.
- The raster-paginated A3 PDF has no text layer; its visual content matches the Menglong export. For a vector/searchable-text version, convert the EMF separately.

## 8. Troubleshooting

| Symptom | Solution |
|---|---|
| `PertWin.exe not found` / `menglong_not_found` | Tell the user to install Menglong network planning software (梦龙网络计划/PERT) first. If already installed, add `--exe "…\PertWin.exe"`, set `MENGLONG_EXE`, or copy `config.example.json` to `config.json` and set `menglong_exe`; run `python -X utf8 scripts/launch_menglong.py --check --json` to verify |
| No Menglong window / launch fails | Make sure you are running on an interactive Windows desktop; `--no-patch` crashes on startup on some machines, so use the default patched launch; make sure no pop-up dialog is blocking the window |
| `.pet` dates/title block not updated | Save in Menglong with `文件 → 存盘` (File → Save); make sure security software did not block the save and do not manually open the same `.pet` in the same directory during automation |
| Activity code rejected | Activity codes must be integers; put codes such as `A01` in the "外文名称" (foreign-language name) field |
| Resource curves missing | Configure resource charts in `设置 → 资源表设置` (Settings → Resource Table Settings), then enable `显示 → 资源图显示 → 含资源曲线` (Display → Resource Chart Display → Include Resource Curves) |
| Title-block name/student ID/supervisor not updated | Edit the title block via right-click → "图注属性" (Title Block Properties); start/end/total duration are calculated from project properties |
| `--pages` / `--width` errors | `--pages auto` derives pages from the EMF aspect ratio; use `--pages 1` for one A3 sheet; `--width` accepts 4000..50000 and must be at least pages×500 |
| Frida missing/attach fails at launch | Run `python -m pip install -r requirements.txt`; the script terminates the suspended process. A leftover `stopped` `PertWin.exe` is a by-product of a Menglong crash and can be ignored or cleared by restarting the desktop |
| Error during EMF export | Make sure the `.pet` has been saved in Menglong, no modal dialog is blocking the window, and the drawing has a valid layout |
