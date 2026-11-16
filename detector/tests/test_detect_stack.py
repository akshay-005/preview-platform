import pytest

from detect_stack import EXIT_UNKNOWN, detect, main


def make_repo(tmp_path, files):
    for name, content in files.items():
        (tmp_path / name).write_text(content)
    return tmp_path


@pytest.mark.parametrize(
    "files, stack, template, port",
    [
        ({"package.json": "{}"}, "node", "node", 3000),
        ({"requirements.txt": "flask\n"}, "python", "python", 8000),
        ({"pyproject.toml": ""}, "python", "python", 8000),
        ({"Pipfile": ""}, "python", "python", 8000),
        ({"pom.xml": "<project/>"}, "java", "java-maven", 8080),
        ({"build.gradle": ""}, "java", "java-gradle", 8080),
        ({"build.gradle.kts": ""}, "java", "java-gradle", 8080),
        ({"go.mod": "module x\n\ngo 1.22\n"}, "go", "go", 8080),
    ],
)
def test_detects_each_stack(tmp_path, files, stack, template, port):
    result = detect(make_repo(tmp_path, files))
    assert result["stack"] == stack
    assert result["template"] == template
    assert result["port"] == port
    assert result["confidence"] == "high"


def test_empty_repo_is_unknown(tmp_path):
    result = detect(tmp_path)
    assert result["stack"] == "unknown"
    assert result["confidence"] == "none"


def test_java_beats_node_when_both_present(tmp_path):
    result = detect(make_repo(tmp_path, {"pom.xml": "<project/>", "package.json": "{}"}))
    assert result["stack"] == "java"
    assert result["confidence"] == "medium"
    assert "node:npm" in result["candidates"]


def test_python_beats_node_when_both_present(tmp_path):
    result = detect(make_repo(tmp_path, {"requirements.txt": "", "package.json": "{}"}))
    assert result["stack"] == "python"
    assert result["confidence"] == "medium"


def test_dockerfile_is_reported(tmp_path):
    result = detect(make_repo(tmp_path, {"package.json": "{}", "Dockerfile": "FROM scratch"}))
    assert result["has_dockerfile"] is True


def test_node_details(tmp_path):
    package = (
        '{"scripts":{"start":"node a.js","build":"tsc"},'
        '"dependencies":{"express":"4"},"engines":{"node":">=20"}}'
    )
    details = detect(make_repo(tmp_path, {"package.json": package, "yarn.lock": ""}))["details"]
    assert details["framework"] == "express"
    assert details["package_manager"] == "yarn"
    assert details["has_start_script"] is True
    assert details["has_build_script"] is True
    assert details["node_version_hint"] == ">=20"


def test_invalid_package_json_does_not_crash(tmp_path):
    result = detect(make_repo(tmp_path, {"package.json": "{not json"}))
    assert result["stack"] == "node"
    assert "warning" in result["details"]


def test_python_framework_detection(tmp_path):
    result = detect(make_repo(tmp_path, {"requirements.txt": "FastAPI==0.110\nuvicorn\n"}))
    assert result["details"]["framework"] == "fastapi"


def test_python_framework_ignores_lookalike_packages(tmp_path):
    result = detect(make_repo(tmp_path, {"requirements.txt": "django-cors-headers\n"}))
    assert result["details"]["framework"] is None


def test_java_version_and_spring_boot(tmp_path):
    pom = (
        "<project><properties><java.version>21</java.version></properties>"
        "<parent><artifactId>spring-boot-starter-parent</artifactId></parent></project>"
    )
    details = detect(make_repo(tmp_path, {"pom.xml": pom}))["details"]
    assert details["java_version_hint"] == "21"
    assert details["spring_boot"] is True


def test_go_version_hint(tmp_path):
    details = detect(make_repo(tmp_path, {"go.mod": "module x\n\ngo 1.22\n"}))["details"]
    assert details["go_version_hint"] == "1.22"


def test_main_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["detect_stack.py", str(tmp_path)])
    assert main() == EXIT_UNKNOWN

    (tmp_path / "package.json").write_text("{}")
    assert main() == 0

    monkeypatch.setattr("sys.argv", ["detect_stack.py", str(tmp_path / "missing")])
    assert main() == 1


def test_github_output_file_is_written(tmp_path, monkeypatch):
    repo = make_repo(tmp_path / "repo" if (tmp_path / "repo").mkdir() is None else tmp_path, {"go.mod": "go 1.22\n"})
    output = tmp_path / "gh_output.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr("sys.argv", ["detect_stack.py", str(repo)])
    assert main() == 0
    content = output.read_text()
    assert "stack=go" in content
    assert "template=go" in content
    assert "has_dockerfile=false" in content