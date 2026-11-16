from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from stacks import RULES

EXIT_UNKNOWN = 2


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def node_details(root: Path) -> dict:
    try:
        data = json.loads(read_text(root / "package.json"))
    except json.JSONDecodeError:
        return {"warning": "package.json is not valid JSON"}
    if not isinstance(data, dict):
        return {"warning": "package.json is not a JSON object"}

    scripts = data.get("scripts") or {}
    deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})}
    engines = data.get("engines") or {}
    framework = next(
        (n for n in ("next", "nuxt", "@nestjs/core", "express", "vite", "react-scripts") if n in deps),
        None,
    )

    if (root / "pnpm-lock.yaml").is_file():
        package_manager = "pnpm"
    elif (root / "yarn.lock").is_file():
        package_manager = "yarn"
    else:
        package_manager = "npm"

    return {
        "framework": framework,
        "package_manager": package_manager,
        "has_start_script": "start" in scripts,
        "has_build_script": "build" in scripts,
        "node_version_hint": engines.get("node"),
    }


def python_details(root: Path) -> dict:
    text = " ".join(
        read_text(root / name).lower() for name in ("requirements.txt", "pyproject.toml", "Pipfile")
    )
    framework = next(
        (n for n in ("fastapi", "flask", "django") if re.search(rf"(?<![\w-]){n}(?![\w-])", text)),
        None,
    )
    return {
        "framework": framework,
        "has_requirements_txt": (root / "requirements.txt").is_file(),
        "has_pyproject": (root / "pyproject.toml").is_file(),
    }


def java_details(root: Path) -> dict:
    text = " ".join(
        read_text(root / name) for name in ("pom.xml", "build.gradle", "build.gradle.kts")
    )
    version = re.search(
        r"<(?:java\.version|maven\.compiler\.release|maven\.compiler\.source)>\s*(\d+(?:\.\d+)?)\s*<",
        text,
    )
    return {
        "java_version_hint": version.group(1) if version else None,
        "spring_boot": "spring-boot" in text or "org.springframework.boot" in text,
        "has_wrapper": (root / "mvnw").is_file() or (root / "gradlew").is_file(),
    }


def go_details(root: Path) -> dict:
    version = re.search(r"^go\s+(\d+\.\d+)", read_text(root / "go.mod"), re.MULTILINE)
    return {"go_version_hint": version.group(1) if version else None}


DETAIL_EXTRACTORS = {
    "node": node_details,
    "python": python_details,
    "java": java_details,
    "go": go_details,
}


def detect(root: Path) -> dict:
    candidates = []
    for rule in RULES:
        found = [marker for marker in rule.markers if (root / marker).is_file()]
        if found:
            candidates.append(
                {
                    "stack": rule.stack,
                    "build_tool": rule.build_tool,
                    "template": rule.template,
                    "port": rule.port,
                    "priority": rule.priority,
                    "markers": found,
                }
            )

    candidates.sort(key=lambda c: -c["priority"])
    has_dockerfile = (root / "Dockerfile").is_file()

    if not candidates:
        return {
            "stack": "unknown",
            "confidence": "none",
            "has_dockerfile": has_dockerfile,
            "candidates": [],
        }

    best = candidates[0]
    return {
        "stack": best["stack"],
        "build_tool": best["build_tool"],
        "template": best["template"],
        "port": best["port"],
        "markers": best["markers"],
        "confidence": "high" if len(candidates) == 1 else "medium",
        "has_dockerfile": has_dockerfile,
        "details": DETAIL_EXTRACTORS[best["stack"]](root),
        "candidates": [f'{c["stack"]}:{c["build_tool"]}' for c in candidates],
    }


def write_github_output(result: dict) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if not target:
        return
    keys = ("stack", "build_tool", "template", "port", "confidence", "has_dockerfile")
    with open(target, "a", encoding="utf-8") as handle:
        for key in keys:
            value = result.get(key, "")
            if isinstance(value, bool):
                value = str(value).lower()
            handle.write(f"{key}={value}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Detect the tech stack of a repository.")
    parser.add_argument("path", nargs="?", default=".", help="repository folder to inspect")
    args = parser.parse_args()

    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 1

    result = detect(root)
    print(json.dumps(result, indent=2))
    write_github_output(result)

    if result["stack"] == "unknown":
        print("error: no supported stack detected", file=sys.stderr)
        return EXIT_UNKNOWN
    return 0


if __name__ == "__main__":
    sys.exit(main())