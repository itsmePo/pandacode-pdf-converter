"""Copy installed Python dependency license notices alongside the portable."""
from importlib.metadata import distributions
from pathlib import Path
import shutil
import sys
out = Path(sys.argv[1]) / "Licencias"
out.mkdir(exist_ok=True)
for dist in distributions():
    name = dist.metadata.get("Name", "dependency")
    for item in dist.files or []:
        if ".dist-info" in str(item) and any(x in item.name.lower() for x in ("license", "copying", "notice", "copyright")):
            src = Path(dist.locate_file(item))
            if src.is_file():
                dest = out / name / str(item).split(".dist-info/", 1)[-1]
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
for candidate in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE"):
    if candidate.is_file():
        shutil.copyfile(candidate, out / "Python-LICENSE.txt")
        break
