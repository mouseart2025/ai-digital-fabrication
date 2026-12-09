# Co-Creation Guide for Maker Educators & Open-Source Contributors

<p align="left">
  <a href="CONTRIBUTING.md">简体中文</a> ｜ <strong>English</strong>
</p>

> **No Python or Git CLI expertise required.** Spend 15 minutes filling out a structured form (or collaborating with your favorite AI assistant) to turn your real caliper measurements, classroom project briefs, and hard-won lab lessons into open engineering memory shared by makers and AI Agents worldwide.

---

## 1. Why We Are Building This Project

General-purpose AI models can write convincing hardware descriptions, yet they still fail routinely at the workbench: guessed module dimensions, floating 3D-printed geometry, conceptual block diagrams instead of real schematics, and PCBs nobody dares send to fabrication.

**`ai-digital-fabrication` bridges AI and physical fabrication** by combining three open pillars:
- **Measured reality (`catalog/`)**: Caliper-verified module dimensions, mounting holes, connector keep-outs, and lab machine tolerances.
- **Deterministic engineering gates (`tools/`)**: Real STL watertightness & collision checks, native KiCad 9 ERC/DRC verification, MCU compilation, and visual QA.
- **Empirical fabrication memory (`knowledge/lessons/`)**: Every real-world failure mode distilled into a reusable lesson card so no student or AI Agent repeats the same mistake.

### What Educators & Makers Gain by Co-Creating
- **Ready-to-teach interactive 3D cockpits**: Submit a classroom brief and receive an offline WebGL 3D assembly + KiCad 9 schematic/PCB showcase you can project directly in class.
- **Less repetitive troubleshooting**: Turning your most common student pitfalls into lesson cards permanently upgrades the AI assistants your students use.
- **Open attribution**: Every contributor is credited directly in the corresponding COTS card, lesson card, evaluation case, and repository acknowledgments under **CC BY-SA 4.0 / MIT**.

---

## 2. Five 15-Minute Zero-Code Ways to Contribute

You don't need to clone the repo or open a terminal. Simply go to the repository's **GitHub Issues → New issue** and pick a template:

| # | Contribution Path | Time | What to Submit | Impact |
|---|---|---|---|---|
| **1** | **Measure a COTS Module Card** | ~10 min | Caliper measurements (L×W×H, mounting hole diameter & pitch, connector orientation, photo/wiki link) | Stops AI Agents from guessing enclosure & PCB hole positions |
| **2** | **Submit a Classroom Project Brief** | ~15 min | A 1-page description of a maker class assignment or competition prompt (goals, constraints, available machines) | Becomes a new AI benchmark case; resulting 3D cockpit returns to your class |
| **3** | **Calibrate Lab Machine Tolerances** | ~10 min | Real clearance & kerf values from your 3D printers (FDM/SLA) or laser cutters (plywood/acrylic) | Helps generated parts fit smoothly on more real school machines |
| **4** | **Log a Fabrication Pitfall (`LSN`)** | ~10 min | A concrete mechanical/electronic/wiring mistake students or AI often make + how to prevent it | Permanently encoded into `AGENTS.md` and `knowledge/lessons/` |
| **5** | **Test-Build a Showcase Project** | 1 session | 3D print or fabricate any project from `showcase/` and report fit, assembly, or wiring feedback | Closes the final mile from digital validation (`E2`) to physical proof (`E3`) |

---

## 3. Quick Start: Co-Create Using Any AI Assistant You Already Know

Even if you only use web-based AI tools (**ChatGPT, Claude, Gemini, Kimi, Doubao, DeepSeek**), you can co-create high-quality cards in minutes:

### Workflow A: Draft a Measured COTS Module Card
1. Measure your module with calipers (board size, mounting holes, tall connectors) and copy its official Wiki/datasheet link.
2. Paste this prompt into your favorite AI chat:
   > I want to contribute a hardware module card to the `ai-digital-fabrication` open-source repository. Please organize the following caliper measurements and official specs into a clean YAML summary (marking which values are caliper-measured `E3` vs datasheet-only `E1`), including dimensions, mounting hole pitch, power budget, and enclosure keep-out notes: **[paste your measurements & link]**
3. Copy the structured output into a GitHub Issue (`01-cots-card`), and maintainers will validate and merge it with your credit.

### Workflow B: Turn a Classroom Idea into a 1-Page Project Brief
1. Paste this prompt into your AI chat:
   > Help me turn this maker classroom idea into a concise 1-page Fab Academy project brief (User Scenario, ≤5 Interaction States, MVP In-Scope / Out-of-Scope, Target Hardware, Available Lab Machines, and Key Physical Risks): **[describe your class project]**
2. Submit the resulting brief via GitHub Issues (`02-classroom-case`).

---

## 4. For Developers Submitting Pull Requests

If you prefer Git PRs:
1. Fork and clone the repository.
2. Follow the naming conventions in [`AGENTS.md`](AGENTS.md) (`catalog/seeed-cots/<slug>.yaml`, `knowledge/lessons/LSN-XXXX-<slug>.md`).
3. Run the automated repository validator before opening a PR:
   ```bash
   python3 scripts/validate_repo.py
   ```
4. Ensure `0 errors` and open a Pull Request describing your measurements or test results.

---

## 5. License

By contributing, you agree that code/scripts are licensed under the **[MIT License](LICENSE)** and documentation, COTS cards, lessons, and hardware designs are licensed under **[CC BY-SA 4.0](LICENSE-CONTENT.md)**.
