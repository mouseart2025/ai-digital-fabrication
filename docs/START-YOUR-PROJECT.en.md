# 3-Minute Quick Start｜Build Your Hardware Project with This Repository

[简体中文](START-YOUR-PROJECT.md) ｜ **English**

This repository is an open-source digital fabrication foundation built on the Fab Academy workflow (v0.7.0). It bundles a measured COTS hardware catalog (`catalog/seeed-cots/`), a 1-page PRD template (`templates/project-prd-template.md`), a project scaffolder (`scripts/init_project.py`), the **Progressive Living Cockpit (`tools/fab_cockpit/` v1.4)**, and real-engine automated verification gates (`tools/fab_gates/`).

## Step 1: Open the Repository in Your AI Tool

Clone the repository locally and open the root folder in any AI coding or agent tool (**WorkBuddy, Cursor, Claude Code, Gemini CLI, Windsurf**, etc.). Your tool will automatically read the unified engineering contract in `AGENTS.md` / `.cursorrules` / `CLAUDE.md`. *(If your agent can run git commands directly, you can also paste this GitHub URL and ask it to clone into your workspace first.)*

- **Required**: Python 3.9+ (core generators, STL checks, and the Living Cockpit compiler stay lightweight with zero heavy dependencies).
- **Recommended Optional Engines**:
  - **[KiCad 9.0+](https://www.kicad.org/)** — enables native schematic ERC, C++ `ZONE_FILLER` copper pour, 0-error DRC, Gerber ZIP, and top/bottom blueprint SVG export (without KiCad you can still complete PRD, concept gallery, and 3D STL stages).
  - **`arduino-cli` or PlatformIO** — enables real ESP32/MCU firmware compilation checks.

## Step 2: Three Ways to Kick Off Your First Session

| Your Starting Point | What to Tell Your AI Agent | Expected First-Turn Output |
|---|---|---|
| **A. Start from a fresh idea (Recommended)** | Describe your hardware idea (e.g., *"desktop Pomodoro timer knob"*), list your available lab machines, and ask it to stay in **Stage 0**, draft `prd.md`, and **immediately compile the Stage 0 skeleton cockpit** | 3–5 focused questions → `prd.md` → browser-ready Stage 0 `guide/index.html` (`S0–S5` stepper + Studio Dark toggle) |
| **B. Start from Seeed modules on your desk** | List the XIAO / Grove modules and 3D printer you already have, and ask the AI to propose 2 weekend-ready interactive builds grounded in `catalog/seeed-cots/` | 2 feasible options compared → pick one to enter Stage 0 PRD + skeleton cockpit |
| **C. Remix the Mechanical Mimosa benchmark** | Start from `projects/01-fab-genome/` (Ø78 mm circular base) and specify what canopy aesthetic or sensor trigger you want to change | Impact checklist → new project PRD & Stage 1 concept options |

### Copy-Paste Progressive Prompts

1. **Stage 0 Kickoff (Align PRD + Light Up Skeleton Cockpit)**:
   ```text
   Please read AGENTS.md first and follow the 6-stage Fab Academy gated workflow to build a new hardware project under projects/:
   [I want to build a desktop Pomodoro timer knob using XIAO ESP32-C3 + EC11 rotary encoder + LED ring, FDM 3D-printed enclosure, USB-C powered.]
   Stay in Stage 0 first: ask 3–5 concise questions to align dimensions, interaction, power, and my lab machines; once aligned, write prd.md and immediately compile a Stage 0 skeleton cockpit (guide/index.html) using tools/fab_cockpit/build_cockpit.py. Wait for my sign-off before writing any CAD or PCB code.
   ```
2. **Stage 1 Multi-Concept Gallery (Pick Industrial Design Before CAD)**:
   ```text
   PRD approved. Move to Stage 1: propose 2–3 distinct industrial design concepts with pros/cons and print-time estimates, add them to concept_options in cockpit-manifest.json, and recompile the cockpit so I can pick one before locking dimensions.
   ```
3. **Stage 3–5 Fresh-Session Handoff (Avoid Long-Context Stalls)**:
   ```text
   Please read AGENTS.md and the existing files in projects/<your-project>/ (prd.md, genome, and guide/cockpit-manifest.json). [Mechanical 3D + dfm_gate] are complete—please continue with [KiCad schematic + 2-layer PCB passing kicad_gate.py] and recompile the cockpit.
   ```

## Step 3: Follow the 6-Stage Progressive Loop (Light Up the Cockpit Step by Step)

1. **Stage 0｜1-Page PRD & Skeleton Cockpit (Gate 0 Sign-Off)**: Align scenario, interaction state machine (≤5 states), and MVP boundaries in `prd.md`, and compile the Stage 0 skeleton `guide/index.html` right away (lights up `S0`, with Studio Dark / Drafting Light toggle).
2. **Stage 1｜Multi-Concept Industrial Design Gallery (Gate 1 Sign-Off)**: Compare 2–3 distinct visual concepts side by side in the cockpit's `concept_options` gallery *before* writing CAD or PCB code.
3. **Stage 2｜Measured Dimensions & Scaffolding**: Verify real dimensions and connector keep-outs in `catalog/seeed-cots/`, run `python3 scripts/init_project.py <slug> --title "<Title>"`, and lock parameters.
4. **Stage 3｜Incremental Mechatronics Generation**: Build in clean increments—**3A Mechanics (STL) → 3B Schematic & 2-Layer PCB → 3C Firmware & BOM**—recompiling the cockpit after each milestone to light up its viewport.
5. **Stage 4｜Real-Engine Automated Hard Gates**: Pass `dfm_gate.py` (watertight & 0 collision), `kicad_gate.py` (0 ERC / 0 DRC with native copper pour), and `firmware_gate.py` (MCU build / SIL tests).
6. **Stage 5｜Cockpit Review & Physical Fabrication**: Inspect the fully lit `guide/index.html` in your browser, download the fabrication package, and log real-world fit measurements back into the knowledge base.

## FAQ

- **Why not ask the AI to generate everything in one chat thread?** Hardware spans 3D geometry, 2-layer PCB routing, and firmware. One overly long session often triggers context compaction loops or stalls during PCB routing. Advancing stage by stage—and **opening a fresh session** with the handoff prompt between major stages—dramatically improves reliability (see [LSN-0027](../knowledge/lessons/LSN-0027-progressive-living-cockpit-and-multi-concept-id-workflow.md)).
- **Can I use this without installing KiCad 9?** Yes. Stages 0–2, the concept gallery, parametric 3D STLs, and geometry collision checks do not require KiCad. Install KiCad 9 whenever you are ready for native ERC/DRC and Gerber export.
- **What if my module isn't in `catalog/seeed-cots/`?** Follow [LSN-0018](../knowledge/lessons/LSN-0018-cots-module-dimension-and-cad-acquisition-pipeline.md): check the official Wiki/datasheet for exact dimensions, mounting hole pitch, and connector orientation before adding a YAML card—never guess dimensions.
- **How do I check repository health?** Run `python3 scripts/validate_repo.py` and confirm `0 errors`.
