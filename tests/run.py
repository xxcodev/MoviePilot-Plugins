"""Run the plain assert tests without third-party packages from the repository root."""
from pathlib import Path
from runpy import run_path

count = 0
for module in sorted(Path(__file__).parent.glob("test_*.py")):
    for key, func in run_path(str(module)).items():
        if key.startswith("test_"):
            func()
            count += 1
print(f"{count} passed")
