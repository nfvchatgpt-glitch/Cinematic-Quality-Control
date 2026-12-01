"""Rebuild the two distribution layouts from the preserved shared skill."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
skill = root / 'cinematic-quality-control'
version = (skill / 'VERSION').read_text().strip()
out = root / 'dist'
out.mkdir(exist_ok=True)
for target, prefix in [('codex', skill.name), ('work-plugin', 'skills/' + skill.name)]:
    with ZipFile(out / f'{skill.name}-v{version}-{target}.zip', 'w', ZIP_DEFLATED) as z:
        if target == 'work-plugin':
            z.write(root / 'packaging/plugin.json', 'plugin.json')
        for path in sorted(skill.rglob('*')):
            if path.is_file() and not any(p in {'__pycache__', '.venv', 'venv'} for p in path.relative_to(skill).parts):
                z.write(path, prefix + '/' + path.relative_to(skill).as_posix())
