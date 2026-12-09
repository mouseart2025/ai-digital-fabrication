# 15-Minute Live Demo Script for Maker Educators

<p align="left">
  <a href="DEMO-GUIDE-for-teachers.md">简体中文</a> ｜ <strong>English</strong>
</p>

This script is designed for live demos and co-creation recruitment with maker educators, Fab Lab instructors, and open-education partners. **Everything works 100% offline**—no venue Wi-Fi required.

## 2-Minute Pre-Demo Offline Checklist

1. Open 3 local browser tabs ahead of time (zero internet needed):
   - Tab 1: `showcase/index.html?lang=en` (Interactive Showcase Gallery)
   - Tab 2: `showcase/epaper-mmwave-sign/index.html?lang=en` or `showcase/vision-ai-gimbal/index.html?lang=en` (AI blind-eval v1.2 3D cockpit)
   - Tab 3: `projects/01-fab-genome/guide/index.html?lang=en` (Human + AI benchmark: Mechanical Mimosa)
2. Open the repository root in Cursor / VS Code with `AGENTS.md` and `catalog/seeed-cots/xiao-esp32s3.yaml` ready in tabs.
3. Keep a terminal open at the repo root to run `python3 scripts/validate_repo.py` live.

## Four-Act Demo Flow (~15 Minutes)

### Act 1｜The Shared Pain Point (2 min)
- **Question to the room**: Why do AI-assisted student hardware projects sound brilliant in chat, yet fall apart the moment they hit the 3D printer or PCB fab?
- **Root cause**: Three missing pieces—**measured module dimensions**, **real-engine hard gates (STL manifold / KiCad DRC)**, and **institutional workshop memory**.

### Act 2｜Show, Don't Tell: Explore Live 3D Cockpits (5 min)
- Open **`showcase/index.html?lang=en`** to showcase 5 real engineering projects spanning 3D printing, laser cutting, and 2-layer PCBs.
- Click into **Edge AI Dual-Axis Vision Gimbal** (`showcase/vision-ai-gimbal/index.html?lang=en`) or **mmWave E-Paper Status Sign** (`showcase/epaper-mmwave-sign/index.html?lang=en`):
  1. Orbit the WebGL 3D assembly and drag the **Explode** slider to reveal watertight STLs and COTS reference volumes;
  2. Click **Parts Matrix** to flatten every structural part onto a grid (ideal for classroom kitting and inspection);
  3. Step through the **Assembly Guide** to highlight each sub-assembly in sequence;
  4. Scroll down to show the **native KiCad 9 schematic (0 ERC errors)** and **2-layer copper-pour PCB blueprints (0 DRC errors)**.
- Briefly switch to **Mechanical Mimosa** (`projects/01-fab-genome/guide/index.html?lang=en`) to show dual-variant (wood vs. origami) parametric design.

### Act 3｜Under the Hood: Why the AI Stops Hallucinating (4 min)
- Switch to the editor and show 3 files (focus on engineering mechanisms, not code syntax):
  1. **`catalog/seeed-cots/` + `catalog/tolerances.yaml`**: Every module card tags evidence levels (`E1/E2/E3`)—unmeasured features require open clearances rather than guessed hole spacing.
  2. **`AGENTS.md`**: Enforces the 6-stage Fab Academy contract (Gate 0 PRD → Gate 1 Sketch → automated STL, KiCad 9, and firmware gates).
  3. **`knowledge/lessons/LSN-0001~0020`**: Every real workshop pitfall becomes a permanent lesson card shared across all AI Agents.

### Act 4｜Invite Co-Creation: 5 Things Anyone Can Do in 15 Minutes (4 min)
- Open **`CONTRIBUTING.en.md`** or GitHub Issues to invite educators to join:
  - **Zero Python or Git PRs required**—just fill out a web form:
    1. Caliper-measure one common lab module for `catalog/`;
    2. Submit one real classroom project brief for `evals/`;
    3. Share real 3D-printer / laser-cutter tolerances from your lab;
    4. Write down one classic student mechatronics pitfall as a lesson card;
    5. Print or fabricate a showcase project and report real-world fit feedback.
- **Closing call-to-action**: Share the Showcase Gallery link in the educator group so everyone can orbit the 3D cockpits right away and claim their first COTS card or classroom brief.
