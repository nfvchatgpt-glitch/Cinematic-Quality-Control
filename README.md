# Cinematic Quality Control & Assistant Editor

Local-first audiovisual quality control for film editing, post-production and DaVinci Resolve workflows.

**Version 0.2.0 — early-stage research and development.**

## Why this project exists

Independent editors, students and small productions need repeatable technical checks without replacing the editor's judgment or sending confidential footage to cloud services. This project explores an accessible workflow for inspecting exported media, collecting time-based evidence and reviewing candidate issues before delivery. It is not a certified mastering or broadcast compliance tool.

## Capabilities and validation

| Capability | Current status |
| --- | --- |
| Black and flash frames, duplicates, freezes, audio silence and near-clipping | Implemented; synthetic regression tests |
| Export comparisons and reference-audio offset | Implemented; synthetic tests |
| Visual QC for flicker, local residuals, motion and color/detail changes | Heuristic screening; synthetic tests for selected cases |
| Content-addressed cache and resumable visual analysis | Implemented; synthetic integration test |
| SyncNet lip-sync offset and drift | Optional inference adapter; offset/drift mathematics tested, real model inference not yet validated |
| DaVinci Resolve inventory and marker planning | Read-only adapter and mock tests; no live Resolve validation; no automatic timeline edits |
| NVIDIA CUDA | Optional PyTorch inference path; not yet tested on GPU |

No adoption, download or external contribution statistics have been established. The project is seeking early testing and feedback. All detections are candidates for professional review, not proof of defects or their absence.

## Quick start

Requires Python 3.10+ and FFmpeg/FFprobe on PATH. The previous and current verification runs used Linux/Python 3.13; Windows installation is documented but not yet independently validated.

```bash
cd cinematic-quality-control
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-v02.txt
python scripts/qc_v02.py doctor
python -m unittest discover -s tests -v
python scripts/qc_v02.py scan /path/to/master.mov --output /path/to/new-report --cache /path/to/private-cache
```

Use a new report directory for each run. Keep media, reports, cache and credentials outside the repository. Reports and cache may include sensitive file paths and metadata.

## Documentation

- [v0.2 workflow and limitations (Italian)](cinematic-quality-control/references/v02.md)
- [Installation and setup (Italian)](cinematic-quality-control/references/setup.md)
- [Validation scope (Italian)](cinematic-quality-control/references/validation-v02.md)
- [Test results](docs/VALIDATION.md)
- [Roadmap](ROADMAP.md)
- [Agent Skill](cinematic-quality-control/SKILL.md)

## Optional integrations

SyncNet requires separately acquired upstream source and weights, a compatible PyTorch installation and verified talking-face regions. Neither model code nor weights are redistributed here. Read the upstream licensing conditions before use. Resolve integration requires a compatible installed scripting API; the marker planner produces a plan only. The original Codex and Work packaging formats can be rebuilt with `python packaging/build.py`. This does not certify installation support in any account.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Please use synthetic or explicitly shareable footage for bug reports. Do not upload client material, credentials or private cache data.

## License

MIT for project-owned source and documentation, subject to the rights of their respective holders. Dependencies, external model code and model weights have separate terms and are not licensed by this repository.
