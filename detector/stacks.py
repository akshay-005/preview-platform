from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    stack: str
    build_tool: str
    markers: tuple[str, ...]
    priority: int
    port: int
    template: str


RULES = (
    Rule("java", "maven", ("pom.xml",), 100, 8080, "java-maven"),
    Rule("java", "gradle", ("build.gradle", "build.gradle.kts"), 100, 8080, "java-gradle"),
    Rule("go", "go", ("go.mod",), 90, 8080, "go"),
    Rule(
        "python",
        "pip",
        ("requirements.txt", "pyproject.toml", "Pipfile", "setup.py"),
        80,
        8000,
        "python",
    ),
    Rule("node", "npm", ("package.json",), 50, 3000, "node"),
)