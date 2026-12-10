# AI Digital Fabrication

[简体中文](README.md) ｜ **English**

[![Version](https://img.shields.io/badge/version-v0.6.2-0F766E?style=flat-square)](CHANGELOG.md) [![3D Showcase](https://img.shields.io/badge/3D_Showcase-8_Projects-D97706?style=flat-square)](https://mouseart2025.github.io/ai-digital-fabrication/showcase/?lang=en) [![License](https://img.shields.io/badge/license-MIT_%2B_CC_BY--SA_4.0-18181B?style=flat-square)](LICENSE) [![CAD%20%2B%20EDA](https://img.shields.io/badge/Engine-WebGL_v1.3_%7C_KiCad_9_%7C_C%2B%2B_SIL-059669?style=flat-square)](tools/)

> **Chaihuo Makerspace × Seeed Studio Open Co-Creation Initiative (v0.6.2)**  
> An open-source engineering foundation that lets human makers, educators, and AI Agents build **real, printable, manufacturable, and inspectable hardware** together—from a single idea to 3D-printable STLs, KiCad 9 schematics & 2-layer PCBs, compiled firmware, and an interactive offline 3D cockpit.

---

## 1. What Is This Project?

If you have ever asked a general-purpose AI to design a piece of hardware, you probably ran into the same walls: guessed dimensions that never fit real modules, unprintable floating geometry, hand-wavy block diagrams instead of real schematics, and PCBs you would never dare send to a fab house.

![Human + Educator + AI Agent Co-Creation Workflow](docs/assets/workflow-en.svg)

**`ai-digital-fabrication` gives AI Agents a real-world engineering backbone**—built on the [Fab Academy](https://fabacademy.org/2026/schedule.html) methodology and field-tested at Chaihuo Makerspace:

1. **Human-in-the-Loop Engineering Contract (`AGENTS.md`)**: Forces AI Agents to align requirements (Gate 0) and get concept sketches approved (Gate 1) *before* writing CAD or PCB code.
2. **Measured COTS Hardware & Tolerance Catalog (`catalog/`)**: **18 measured Seeed Studio COTS module cards** (exact dimensions, mounting holes, keep-outs, and evidence levels) plus lab 3D-printing and laser-cutting tolerance baselines.
3. **Real-Engine Automated Hard Gates (`tools/`)**: Verified by real engineering engines—not AI self-praise—including watertight STL & collision checks, native KiCad 9 schematic ERC (0 errors) + 2-layer copper-poured PCB DRC (0 errors), real MCU compilation (`arduino-cli` / PlatformIO), and automated visual QA.
4. **Zero-CDN Interactive 3D Cockpit (`showcase/`)**: Every project compiles into a single self-contained HTML file where students and makers can rotate 3D assemblies in WebGL, flatten all parts into a Parts Matrix, step through assembly instructions, and inspect native KiCad 9 schematics and PCB blueprints.

| Dimension | Generic AI Chat | AI Agent + This Repository |
|---|---|---|
| **Module Dimensions** | Guessed from memory; parts don't fit | Grounded in measured `catalog/` YAML cards + official datasheet verification |
| **3D Mechanics** | Concept renders or non-manifold meshes | Single-source parametric Python scripts; watertight (`open_edges=0`) & collision-checked |
| **Electronics & PCB** | Conceptual diagrams; not manufacturable | Native KiCad 9 schematic (0 ERC errors) + 2-layer copper-pour PCB (0 DRC errors) + Gerbers |
| **Classroom Handoff** | Scattered files and broken links | One offline interactive 3D cockpit HTML + ready-to-fabricate ZIP package |

---

## 2. Live Showcase: 8 Interactive 3D Engineering Cockpits

No installation required. Click any link below to **orbit the 3D assembly, toggle the Parts Matrix, step through assembly instructions, and inspect native KiCad 9 schematics & PCB layers** right in your browser:

- 👉 **[Open the AI Digital Fabrication Showcase Gallery (All 8 Projects)](https://mouseart2025.github.io/ai-digital-fabrication/showcase/?lang=en)** *(or open `showcase/index.html` locally offline)*

| Featured Project | Mode | Core Hardware & Process | Verified Hard-Gate Results | Live 3D Cockpit |
|---|---|---|---|---|
| **Mechanical Mimosa Desk Lamp** | Human + AI Benchmark (Project 01) | Ø78 mm circular 2L PCB · 1218-N20 worm gear · ISO-53 gears · Wood/Origami dual variants | 9× watertight STLs · 9/9 PCB DRC PASS · 12-step animated assembly | [Open 3D Cockpit](https://mouseart2025.github.io/ai-digital-fabrication/projects/01-fab-genome/guide/?lang=en) |
| **Solar LiPo Outdoor Weather Node** | AI Blind Eval **First v0.6 100/100** (pilot-09) | XIAO ESP32-S3 · 3-tier louver hood · Puncture-isolated 18650 box · SS34 + AO3401A solar path | 9× strictly 2-manifold STLs · KiCad 9 ERC 0 & DRC 0/0 · Real C++ SIL 672-cycle PASS | [Open 3D Cockpit](https://mouseart2025.github.io/ai-digital-fabrication/showcase/lipo-solar-node/?lang=en) |
| **mmWave E-Paper Status Sign** | AI Blind Eval **First v0.5 100/100** (pilot-04) | XIAO ESP32-S3 · 24 GHz mmWave Radar · 2.9" E-Paper · 1.7 mm RF window · P-MOS power gate | 3× watertight STLs · KiCad 9 ERC 0 & DRC 0/0 · PlatformIO ESP32-S3 compile PASS | [Open 3D Cockpit](https://mouseart2025.github.io/ai-digital-fabrication/showcase/epaper-mmwave-sign/?lang=en) |
| **Edge AI Dual-Axis Vision Gimbal** | AI Blind Eval Pick (pilot-05) | XIAO ESP32-S3 · Grove Vision AI V2 · Dual ES08A servos · 62° FOV shroud | 9× watertight STLs · 0 swept collision · KiCad 9 ERC 0 & DRC 0/0 · MCU compile PASS | [Open 3D Cockpit](https://mouseart2025.github.io/ai-digital-fabrication/showcase/vision-ai-gimbal/?lang=en) |
| **Desktop AI Voice Hub** | AI Blind Eval **v0.5 Held-Out 100/100** (pilot-06) | Ø150 acoustic enclosure · reSpeaker XVF3800 · MAX98357A · Hardware DPDT mute | 5× watertight STLs · 2L PCB DRC 0/0 (0 zigzags) · KiCad 9 schematic ERC 0 | [Open 3D Cockpit](https://mouseart2025.github.io/ai-digital-fabrication/showcase/voice-hub/?lang=en) |
| **Desktop Smart Micro-Climate Planter** | AI Blind Eval **Wave 4 Held-Out 100/100** (pilot-07) | XIAO ESP32-S3 · Dry/wet ≥6 mm weir + drip loop · 5V inductive pump protection · Pull-out drawer | 8× watertight STLs · KiCad 9 ERC 0 & 2L PCB DRC 0/0 (0 zigzags) · Dry-run safety tests | [Open 3D Cockpit](https://mouseart2025.github.io/ai-digital-fabrication/showcase/smart-planter/?lang=en) |
| **Ergonomic Macro & MIDI Knob Deck** | AI Blind Eval **Wave 4 Held-Out 100/100** (pilot-08) | XIAO ESP32-S3 · 12° angled shell · 4×MX switch plate · Knurled EC11 encoder · 4 light pipes | 8× watertight STLs · KiCad 9 ERC 0 & 2L PCB DRC 0/0 (0 zigzags) · 32 host checks | [Open 3D Cockpit](https://mouseart2025.github.io/ai-digital-fabrication/showcase/macro-knob-deck/?lang=en) |
| **Hybrid-Process Smart Bin** | AI Blind Eval Pick (pilot-03) | 3 mm birch plywood laser-cut body + 3D-printed linkage + XIAO carrier PCB | Laser + FDM hybrid assembly · KiCad 9 DRC 0 · 1-day workshop ready | [Open 3D Cockpit](https://mouseart2025.github.io/ai-digital-fabrication/showcase/smart-bin/?lang=en) |

---


![Live Interactive 3D Engineering Cockpit: Edge AI Dual-Axis Vision Gimbal (WebGL 3D + Parts Catalog + Step-by-Step Assembly)](docs/assets/cockpit-pilot05.png)

> **Real End-to-End Outputs (`pilot-04` mmWave E-Paper Sign · First v0.5 100/100)**: Generated from a 1-page brief—concept sketch, KiCad 9 2-layer copper-pour PCB, and engineering wiring harness:
>
> | Concept Sketch & Enclosure Redlines | KiCad 9 2-Layer PCB (0 DRC Errors) | Engineering Wiring Harness |
> |---|---|---|
> | ![Concept Sketch](docs/assets/concept-pilot04.png) | ![KiCad 9 2L PCB](docs/assets/pcb-fcu-pilot04.png) | ![Engineering Wiring](docs/assets/wiring-pilot04.png) |

## 3. How to Use This Repository

### Path A｜For Educators & Classroom Demos (Zero Code · 1 Minute)

1. **Present live in class**: Open the [Online Showcase Gallery](https://mouseart2025.github.io/ai-digital-fabrication/showcase/?lang=en) to let students interactively inspect real 3D assemblies, wiring harnesses, and 2-layer PCBs.
2. **Fabricate in your lab**: Follow the benchmark [Manufacturing Guide](projects/01-fab-genome/reproduction/manufacturing-guide.md) and [Physical Verification Checklist](projects/01-fab-genome/reproduction/verification-checklist.md).
3. **Co-create without coding**: See [`CONTRIBUTING.md`](CONTRIBUTING.en.md) for 15-minute zero-code contribution paths (including using familiar web AI tools).

### Path B｜Build a New Hardware Project with Your AI Agent (3 Steps)

**Step 1: Clone the repository and open the folder in your AI coding tool**

```bash
git clone https://github.com/mouseart2025/ai-digital-fabrication.git
cd ai-digital-fabrication
```

Works out of the box with **Cursor, Claude Code, Gemini CLI, Windsurf**, or any agent that reads workspace files (`AGENTS.md`, `.cursorrules`, `CLAUDE.md`).

**Step 2: Paste this starter prompt into your AI chat (replace the bracketed idea)**

> Please read `AGENTS.md` first and follow the 6-stage Fab Academy gated workflow to design a new hardware project:  
> **[I want to build a desktop air-quality reminder gadget using XIAO ESP32-S3 + sensor, 3D-printed enclosure, USB-C powered.]**  
> Start at **Stage 0**: ask concise clarifying questions and draft `prd.md`. **Wait for my approval before sketching concepts or writing any code.**

**Step 3: Review at 3 human sign-off gates**

1. **Approve PRD (Gate 0)**: Lock dimensions, power budget, MVP scope, and available lab machines.
2. **Approve Concept Sketch (Gate 1)**: Confirm visual form, assembly strategy, and `catalog/` components.
3. **Inspect & Fabricate (Gate 2)**: Let the AI generate STLs, KiCad 9 schematics & PCBs, firmware, and the 3D cockpit, verified by automated hard gates—then inspect in your browser and send to your 3D printer, laser cutter, or PCB fab.

### Path C｜For Developers: Run Individual Hard Gates & Compilers

- **Required**: Python 3.10+ (core toolchain stays lightweight; `manifold3d` optional for advanced CSG booleans).
- **Recommended Real Engines** (for full automated verification):
  - [KiCad 9.0+](https://www.kicad.org/download/) — native schematic ERC, C++ `ZONE_FILLER` copper pour, PCB DRC, Gerber/SVG export.
  - `arduino-cli` or PlatformIO — real MCU firmware compilation.

```bash
# 1. Validate catalog cards, markdown docs, and links
python3 scripts/validate_repo.py

# 2. Check STL watertight manifoldness (open_edges == 0)
python3 tools/fab_gates/stl_gate.py <path-to-stl-dir>

# 3. Run KiCad 9 copper pour + DRC (or pass a .kicad_sch file for ERC)
python3 tools/fab_gates/kicad_gate.py <path-to-board.kicad_pcb>

# 4. Compile a single-file offline WebGL 3D cockpit (v1.3)
python3 tools/fab_cockpit/build_cockpit.py <project>/guide/cockpit-manifest.json
```

---

## 4. Co-Create with Us

What AI hardware design lacks most is not better chat—it is **real caliper measurements, workshop tolerances, authentic classroom briefs, and hard-won fabrication lessons** from makers and educators.

You can contribute in **15 minutes with zero coding** via GitHub Issues (see [`CONTRIBUTING.md`](CONTRIBUTING.en.md)):

1. **Measure a COTS module card** (`catalog/seeed-cots/`) so AI Agents stop guessing mounting holes.
2. **Submit a classroom project brief** (`evals/`) to benchmark AI Agents and bring 3D cockpits back to your students.
3. **Share your lab tolerances** (`catalog/tolerances.yaml`) for your 3D printers and laser cutters.
4. **Log a fabrication pitfall** (`knowledge/lessons/LSN-XXXX`) so every future AI Agent avoids it permanently.
5. **Test-build a showcase project** and report real-world fit and assembly feedback.

---

## 5. Repository Map

<details>
<summary>Expand full directory tree and documentation links</summary>

```text
.
├── AGENTS.md             # Unified AI Agent engineering contract & safety redlines
├── CONTRIBUTING.md       # Educator & community co-creation guide
├── showcase/             # Offline/online interactive 3D cockpit gallery (8 projects)
├── catalog/              # 18 measured Seeed COTS YAML cards + lab tolerance tables
├── tools/                # Deterministic toolchain (fab_gates / fab_cockpit v1.3 / fab_sch / fab_cad / fab_wiring)
├── evals/                # Fab Academy shadow evaluation suite & automated grading harness
├── projects/             # End-to-end benchmark project (Project 01 Mechanical Mimosa)
├── knowledge/            # 25 empirical lessons (LSN-0001~0025) & 5 engineering reviews (REVIEW-0001~0005)
├── research/             # AI + EDA/CAD landscape evidence cards (RES-0001~0015)
├── skills/               # Fab Academy 2026 skill tree & competency cards
├── context/              # Chaihuo Makerspace lab profile & manufacturing baselines
├── docs/                 # Quick-start guide, 15-min teacher demo script & architecture (ARCH v0.3)
├── scripts/              # Repo validator, project scaffolder & shadow eval runner
└── templates/            # Standard templates for PRDs, COTS cards, lessons & build logs
```

- **Online Docs Site**: [https://mouseart2025.github.io/ai-digital-fabrication/](https://mouseart2025.github.io/ai-digital-fabrication/)
- **Getting Started**: [3-Minute Quick Start](docs/START-YOUR-PROJECT.en.md) ｜ [15-Min Teacher Demo Guide](docs/DEMO-GUIDE-for-teachers.en.md) ｜ [Co-Creation Guide](CONTRIBUTING.en.md)
- **Architecture & Contract**: [`AGENTS.md`](AGENTS.md) ｜ [System Architecture ARCH v0.3](docs/ARCH-v0.3-self-evolving-fab-agent.md)

</details>

---

## 6. Scope & Safety Notice

- **Current Hardware Focus**: Measured COTS cards currently center on **Seeed Studio XIAO + Grove** modules, with fabrication pipelines tuned for desktop **FDM 3D printing, laser cutting, and 2-layer FR-4 PCBs**. Community PRs for ESP32, RP2040, Arduino, and Raspberry Pi modules are warmly welcome.
- **Physical Safety Redline**: Automated gates dramatically reduce bad geometry, PCB shorts, and dimension hallucinations, but **never replace human engineering sign-off**. Always inspect Gerbers before ordering, check fit on first-article prints, use current-limited bench power for first bring-up, and follow proper electrical safety for mains or LiPo batteries.

---

## 7. License

This repository uses a **dual-license model** so makers, schools, and developers can reuse code and educational hardware designs with clarity:

| Scope | License | Summary |
|---|---|---|
| **Code, tools, scripts, generators & firmware** (`tools/`, `scripts/`, `firmware/`) | **[MIT License](LICENSE)** | Permissive reuse for personal, educational, and commercial projects |
| **Docs, curriculum, lessons, COTS cards & hardware designs** (`docs/`, `knowledge/`, `catalog/`, `projects/`, `showcase/` CAD/PCB files) | **[CC BY-SA 4.0](LICENSE-CONTENT.md)** | Free to teach, adapt, and share with attribution and ShareAlike |

**Baseline References**: [Fab Academy 2026 Schedule](https://fabacademy.org/2026/schedule.html) ｜ [Fab Academy 2026 Weekly Assignments (ChaiHuo)](https://fabacademy.org/2026/labs/chaihuo/docs/assignments_requirements/)
