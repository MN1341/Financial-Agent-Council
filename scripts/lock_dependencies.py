"""Pin the installed dependency closure for the current Python/platform."""

from importlib.metadata import distribution
from pathlib import Path
import platform
import sys

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
environment = default_environment()
pending = [
    Requirement(line.strip())
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.lstrip().startswith("#")
]
visited = set()
versions = {}
while pending:
    requirement = pending.pop()
    dist = distribution(requirement.name)
    if requirement.specifier and not requirement.specifier.contains(dist.version, prereleases=True):
        raise RuntimeError(f"Installed {requirement.name}=={dist.version} violates {requirement}")
    name = canonicalize_name(requirement.name)
    versions[name] = dist.version
    extras = frozenset(requirement.extras)
    key = (name, extras)
    if key in visited:
        continue
    visited.add(key)
    for raw in dist.requires or []:
        dependency = Requirement(raw)
        if dependency.marker is None or any(
            dependency.marker.evaluate({**environment, "extra": extra})
            for extra in ("", *extras)
        ):
            pending.append(dependency)

header = f"# Generated for Python {sys.version_info.major}.{sys.version_info.minor} on {platform.system()} {platform.machine()}.\n"
output = header + "".join(f"{name}=={version}\n" for name, version in sorted(versions.items()))
(ROOT / "requirements.lock.txt").write_text(output, encoding="utf-8")
print(f"Pinned {len(versions)} distributions.")
