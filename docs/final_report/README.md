# Final report reproduction

The scientific source artefacts are frozen. These report utilities perform offline reads and write only under `docs/final_report/`.

From the repository root:

```bash
python3 docs/final_report/scripts/recalculate_original_sensitivity.py
python3 docs/final_report/scripts/generate_report_assets.py
# Optional local PNG rasterisation (requires glycin-thumbnailer):
HCAI_RENDER_PNG=1 python3 docs/final_report/scripts/generate_report_assets.py
```

The first command rebuilds the original-blind analysis using a temporary annotation package. The second regenerates CSV tables and SVG figures. Colour PNG files were rasterized locally from the SVG sources; SVG is the canonical editable format. Neither command calls IAedu, executes Proposer/Critic, trains a model, or changes frozen artefacts.

Primary outputs:

- `FINAL_PROJECT_REPORT.md`: submission article.
- `DETAILED_EXPERIMENTAL_ANALYSIS.md`: 30-scenario audit and full results.
- `REPORT_VERIFICATION.md`: requirement, provenance, denominator, and claim checks.
