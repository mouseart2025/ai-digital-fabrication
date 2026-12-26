# Hardware Ecosystem Profiles (`catalog/profiles/`)

`catalog/profiles/*.yaml` defines single-source-of-truth hardware allowlist and route constraints consumed by `ai-digital-fabrication` and downstream ecosystems (`aks-studio`, `fusion-badge-studio`).

## Built-in Profiles

| Profile ID | Downstream Consumer | Default Route | Allowed Routes | Key Constraints |
| :--- | :--- | :--- | :--- | :--- |
| `general` | `ai-digital-fabrication` | `cots-modular` | `cots-modular`, `hybrid-carrier`, `custom-pcb` | Full Seeed AI-Ready catalog |
| `edu-aks-v2` | `aks-studio` | `cots-modular` | `cots-modular` | Solderless XIAO + Grove only; excludes AC mains relay / industrial CAN / mini PCIe |
| `fusion-badge` | `fusion-badge-studio` | `hybrid-carrier` | `hybrid-carrier`, `custom-pcb` | Slim badge/wearable carrier envelopes (`<= 14 mm`); Fusion SMT carrier ready |

## Downstream Integration Contract

All downstream apps consume the exact same compiled index (`catalog/capability_index.json`), fast query CLI (`scripts/query_catalog.py`), and preflight gate (`tools/fab_gates/bom_preflight.py`):

```bash
# 1. AKS Studio (classroom solderless kit)
python3 scripts/query_catalog.py \
  --need "wifi,oled,temperature,buzzer" \
  --profile edu-aks-v2 \
  --record-gaps log/catalog-gaps.yaml

# 2. Fusion Badge Studio (slim custom carrier badge)
python3 scripts/query_catalog.py \
  --need "epaper,nfc,battery" \
  --profile fusion-badge \
  --record-gaps log/catalog-gaps.yaml

# 3. Electrical & Envelope Preflight (works for any profile)
python3 tools/fab_gates/bom_preflight.py \
  --models xiao-esp32c6,grove-oled-display-096,grove-sht41 \
  --mode cots-modular \
  --target-thickness-mm 35

# 4. Harvest OUT_OF_CATALOG gaps back to expansion pool backlog
python3 scripts/harvest_catalog_gaps.py \
  --scan-dir projects \
  --scan-dir ../aks-studio \
  --out catalog/catalog-gaps-backlog.yaml
```

You can also pass a custom external profile path directly to `--profile path/to/custom-profile.yaml` without modifying `ai-digital-fabrication`.
