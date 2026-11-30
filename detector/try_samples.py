import json
import subprocess
import sys
import tempfile
from pathlib import Path

DETECTOR = Path(__file__).parent / "detect_stack.py"

SAMPLES = {
    "node": {
        "files": {
            "package.json": '{"name":"a","scripts":{"start":"node index.js"},"dependencies":{"express":"4"},"engines":{"node":">=20"}}'
        },
        "expect": ("node", "high", 0),
    },
    "python": {
        "files": {"requirements.txt": "fastapi==0.110\nuvicorn\n"},
        "expect": ("python", "high", 0),
    },
    "java": {
        "files": {
            "pom.xml": "<project><properties><java.version>21</java.version></properties><parent><artifactId>spring-boot-starter-parent</artifactId></parent></project>"
        },
        "expect": ("java", "high", 0),
    },
    "go": {
        "files": {"go.mod": "module x\n\ngo 1.22\n"},
        "expect": ("go", "high", 0),
    },
    "mixed": {
        "files": {"pom.xml": "<project/>", "package.json": "{}"},
        "expect": ("java", "medium", 0),
    },
    "empty": {
        "files": {},
        "expect": ("unknown", "none", 2),
    },
}


def run_sample(name, sample):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for filename, content in sample["files"].items():
            (root / filename).write_text(content, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(DETECTOR), str(root)],
            capture_output=True,
            text=True,
        )

    result = json.loads(proc.stdout)
    actual = (result["stack"], result["confidence"], proc.returncode)
    passed = actual == sample["expect"]
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name:<8} expected={sample['expect']} actual={actual}")
    if not passed:
        print(proc.stdout)
        print(proc.stderr)
    return passed


def main():
    results = [run_sample(name, sample) for name, sample in SAMPLES.items()]
    total = len(results)
    passed = sum(results)
    print(f"\n{passed}/{total} samples passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())