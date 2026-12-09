# 3-Minute Quick Start｜Build Your Hardware Project with This Repository

<p align="left">
  <a href="START-YOUR-PROJECT.md">简体中文</a> ｜ <strong>English</strong>
</p>

This repository is an open-source digital fabrication foundation built on the Fab Academy workflow. It bundles a measured COTS hardware catalog (`catalog/seeed-cots/`), a 1-page PRD template (`templates/project-prd-template.md`), a project scaffolder (`scripts/init_project.py`), and automated real-engine verification gates (`tools/fab_gates/`).

## Step 1: Clone the Repository Locally

Clone the repository and open the root folder in any AI coding or agent tool (**Cursor, Claude Code, Gemini CLI, Windsurf**, etc.). Your AI tool will automatically pick up the unified engineering contract in `AGENTS.md` / `.cursorrules` / `CLAUDE.md`.

- **Required**: Python 3.10+ (core generators and validators keep dependencies minimal).
- **Recommended Optional Engines**:
  - **KiCad 9.0+** (enables native schematic ERC, C++ `ZONE_FILLER` copper pour, 0-error DRC, Gerber ZIP, and top/bottom blueprint SVG export; without KiCad you can still complete PRD, concept sketches, and 3D STL generation).
  - **`arduino-cli` or PlatformIO** (enables real ESP32/MCU firmware compilation checks).

## Step 2: Three Ways to Kick Off Your First Session

| Your Starting Point | What to Tell Your AI Agent | Expected First-Turn Output |
|---|---|---|
| **A. Start from a fresh idea (Recommended)** | Describe your hardware idea (e.g., *"desktop auto-watering planter"*), list your available lab machines, and ask it to draft a 1-page PRD via `templates/project-prd-template.md` before sketching concepts | 1 round of focused questions → `prd.md` → concept sketch & power/signal block diagram |
| **B. Start from Seeed modules on your desk** | List the XIAO / Grove modules and 3D printer you already have, and ask the AI to propose 2 weekend-ready interactive builds grounded in `catalog/seeed-cots/` | 2 feasible options compared → pick one to enter Stage 0 PRD |
| **C. Remix the Mechanical Mimosa benchmark** | Start from `projects/01-fab-genome/` (Ø78 mm circular base) and specify what canopy aesthetic or sensor trigger you want to change | Impact checklist → new project PRD & concept sketch |

## Step 3: Follow the 6-Stage Fab Academy Gated Loop

1. **Stage 0｜1-Page PRD (Gate 0 Human Sign-Off)**: Align scenario, interaction state machine (≤5 states), MVP boundaries, dimensions, and power budget in `projects/<slug>/prd.md`.
2. **Stage 1｜Concept Sketch & System Diagram (Gate 1 Human Sign-Off)**: Review multi-view form sketches, assembly strategy, and power/signal architecture *before* any CAD or PCB code is written.
3. **Stage 2｜Measured Dimensions & Scaffolding**: Verify real dimensions and connector keep-outs in `catalog/seeed-cots/`, run `python3 scripts/init_project.py <slug> --title "<Title>"`, and lock `constraints.yaml`.
4. **Stage 3｜Single-Source Mechatronics Generation**: Generate watertight STLs, laser SVGs, KiCad 9 schematics (`tools/fab_sch/build_schematic.py`), 2-layer PCBs, firmware, and 1:1 BOM CSVs from a single source of truth.
5. **Stage 4｜Real-Engine Automated Hard Gates**: Pass STL watertight/collision checks, KiCad 9 ERC + copper-pour DRC (0 errors), and firmware compilation checks.
6. **Stage 5｜Interactive 3D Cockpit & Physical Fabrication**: Compile `guide/index.html` via `tools/fab_cockpit/build_cockpit.py`, inspect in your browser, download the fabrication ZIP, and log real-world fit measurements back into the knowledge base.

## FAQ

- **Can I use this without installing KiCad 9?** Yes. Stages 0–3, parametric 3D STLs, and geometry collision checks do not require KiCad. Install KiCad 9 whenever you are ready for native ERC/DRC and Gerber export.
- **What if my module isn't in `catalog/seeed-cots/`?** Follow `knowledge/lessons/LSN-0018-cots-module-dimension-and-cad-acquisition-pipeline.md`: check the official Wiki/datasheet for exact dimensions, mounting hole pitch, and connector orientation before adding a YAML card—never guess dimensions.
- **How do I check repository health?** Run `python3 scripts/validate_repo.py` and confirm `0 errors`.
