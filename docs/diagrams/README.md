# Diagrams (Mermaid + SVG)

This folder contains diagrams you can insert into the report.

## What’s Here
- `*.mmd`: Mermaid sources (editable).
- `*.svg`: Clean, print-friendly SVG diagrams.

## Quick Render Options

### Option A: Mermaid Live (no install)
1. Open https://mermaid.live
2. Paste the contents of a `.mmd` file
3. Export as PNG/SVG and insert into Word

### Option B: Render locally (Node)
From repo root:
```bash
cd /home/shetty/5g-ai-capstone-v2
npm -y --silent init >/dev/null 2>&1 || true
npm -s i -D @mermaid-js/mermaid-cli

# Example render
npx -s mmdc -i docs/diagrams/system_architecture.mmd -o docs/diagrams/system_architecture.svg
```

### Option C: Screenshot
Open the SVG in browser and screenshot at high zoom (200%+).

