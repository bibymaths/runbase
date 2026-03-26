"""Backend tests for tool integration adapter templates.

Covers all four runner adapters:
- PythonSubmoduleRunner  (runtime_type=python, install_mode=submodule)
- PythonPypiRunner       (runtime_type=python, install_mode=pypi)
- CppSubmoduleRunner     (runtime_type=cpp,    install_mode=submodule)
- CppBinaryRunner        (runtime_type=cpp,    install_mode=binary)

For each adapter the tests verify:
- validate_config    — detects missing / incomplete tool configuration
- render_command     — produces the expected argument list from templates
- prepare_workdir    — creates the working directory and validates assumptions
- collect_artifacts  — harvests output files using artifact_rules_json
- adapter-specific helpers (ensure_installed, _is_importable, _build, …)

Registry tests verify get_runner / list_runners / register_runner.
"""

from __future__ import annotations

import stat
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from app.runners.cpp_binary import CppBinaryRunner
from app.runners.cpp_submodule import CppSubmoduleRunner
from app.runners.python_pypi import PythonPypiRunner
from app.runners.python_submodule import PythonSubmoduleRunner
from app.runners.registry import (
    UnknownRunnerError,
    get_runner,
    list_runners,
    register_runner,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_tool(**kwargs) -> SimpleNamespace:
    """Build an in-memory tool-like object without touching the database.

    Returns a SimpleNamespace that satisfies the attribute contract expected
    by all runner methods, without requiring SQLAlchemy instrumentation.
    """
    defaults = {
        "id": "test-tool-id",
        "slug": "test-tool",
        "name": "Test Tool",
        "runtime_type": "python",
        "install_mode": "submodule",
        "source_reference": None,
        "package_name": None,
        "executable_path": None,
        "entrypoint": None,
        "version": None,
        "default_command_template": None,
        "input_schema_json": None,
        "output_schema_json": None,
        "artifact_rules_json": None,
        "resource_defaults_json": None,
        "is_active": True,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def _make_job_input(input_json: dict | None = None) -> MagicMock:
    """Build a minimal mock JobInput."""
    ji = MagicMock()
    ji.input_json = input_json
    return ji


# ===========================================================================
# Registry
# ===========================================================================


class TestRegistry:
    def test_get_runner_python_submodule(self) -> None:
        runner = get_runner("python", "submodule")
        assert isinstance(runner, PythonSubmoduleRunner)

    def test_get_runner_python_pypi(self) -> None:
        runner = get_runner("python", "pypi")
        assert isinstance(runner, PythonPypiRunner)

    def test_get_runner_cpp_submodule(self) -> None:
        runner = get_runner("cpp", "submodule")
        assert isinstance(runner, CppSubmoduleRunner)

    def test_get_runner_cpp_binary(self) -> None:
        runner = get_runner("cpp", "binary")
        assert isinstance(runner, CppBinaryRunner)

    def test_get_runner_case_insensitive(self) -> None:
        runner = get_runner("Python", "PyPI")
        assert isinstance(runner, PythonPypiRunner)

    def test_unknown_runtime_raises(self) -> None:
        with pytest.raises(UnknownRunnerError, match="No runner registered"):
            get_runner("rust", "cargo")

    def test_list_runners_returns_all_four(self) -> None:
        runners = list_runners()
        keys = {(r["runtime_type"], r["install_mode"]) for r in runners}
        assert ("python", "submodule") in keys
        assert ("python", "pypi") in keys
        assert ("cpp", "submodule") in keys
        assert ("cpp", "binary") in keys

    def test_list_runners_has_class_name(self) -> None:
        runners = list_runners()
        class_names = {r["runner_class"] for r in runners}
        assert "PythonSubmoduleRunner" in class_names
        assert "PythonPypiRunner" in class_names
        assert "CppSubmoduleRunner" in class_names
        assert "CppBinaryRunner" in class_names

    def test_register_custom_runner(self, monkeypatch) -> None:
        """Custom runner can be registered without leaking into the global registry."""
        import app.runners.registry as reg_mod

        original = dict(reg_mod._REGISTRY)
        monkeypatch.setattr(reg_mod, "_REGISTRY", dict(original))

        class DummyRunner(PythonPypiRunner):
            pass

        register_runner("custom", "demo", DummyRunner)
        runner = get_runner("custom", "demo")
        assert isinstance(runner, DummyRunner)
        # Verify the global registry is NOT modified (monkeypatch restores it)
        assert ("custom", "demo") not in original

    def test_error_message_includes_available_keys(self) -> None:
        with pytest.raises(UnknownRunnerError, match="Available"):
            get_runner("nonexistent", "nowhere")


# ===========================================================================
# PythonSubmoduleRunner
# ===========================================================================


class TestPythonSubmoduleValidateConfig:
    def test_valid_config(self) -> None:
        tool = _make_tool(
            source_reference="/some/path",
            default_command_template="python -m mytool --input ${input_file}",
        )
        problems = PythonSubmoduleRunner.validate_config(tool)
        assert problems == []

    def test_valid_config_entrypoint_fallback(self) -> None:
        tool = _make_tool(
            source_reference="/some/path",
            entrypoint="python -m mytool",
        )
        problems = PythonSubmoduleRunner.validate_config(tool)
        assert problems == []

    def test_missing_source_reference(self) -> None:
        tool = _make_tool(
            source_reference=None,
            default_command_template="echo hi",
        )
        problems = PythonSubmoduleRunner.validate_config(tool)
        assert any("source_reference" in p for p in problems)

    def test_missing_command_and_entrypoint(self) -> None:
        tool = _make_tool(
            source_reference="/some/path",
            default_command_template=None,
            entrypoint=None,
        )
        problems = PythonSubmoduleRunner.validate_config(tool)
        assert any("entrypoint" in p or "command_template" in p for p in problems)

    def test_both_fields_missing_returns_two_problems(self) -> None:
        tool = _make_tool(
            source_reference=None,
            default_command_template=None,
            entrypoint=None,
        )
        problems = PythonSubmoduleRunner.validate_config(tool)
        assert len(problems) == 2


class TestPythonSubmoduleRenderCommand:
    def test_renders_template(self) -> None:
        tool = _make_tool(
            source_reference="/src",
            default_command_template=(
                "python -m example_tool --input ${input_file}"
                " --output ${workdir}/result.txt --mode ${mode}"
            ),
        )
        job_input = _make_job_input(
            {"input_file": "/data/seq.fasta", "mode": "thorough"}
        )
        runner = PythonSubmoduleRunner()
        with patch(
            "app.runners.python_submodule.settings"
        ) as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, job_input)

        assert cmd[0] == "python"
        assert "--input" in cmd
        assert "/data/seq.fasta" in cmd
        assert "--mode" in cmd
        assert "thorough" in cmd

    def test_default_mode_injected_when_missing(self) -> None:
        tool = _make_tool(
            source_reference="/src",
            default_command_template=(
                "python -m mytool --mode ${mode}"
            ),
        )
        # input_json has no 'mode' key — runner should inject "fast"
        job_input = _make_job_input({})
        runner = PythonSubmoduleRunner()
        with patch("app.runners.python_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, job_input)

        assert "fast" in cmd

    def test_falls_back_to_entrypoint_when_no_template(self) -> None:
        tool = _make_tool(
            source_reference="/src",
            default_command_template=None,
            entrypoint="python -m mytool --verbose",
        )
        runner = PythonSubmoduleRunner()
        with patch("app.runners.python_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, None)

        assert cmd == ["python", "-m", "mytool", "--verbose"]

    def test_no_template_no_entrypoint_returns_echo(self) -> None:
        tool = _make_tool(
            source_reference="/src",
            default_command_template=None,
            entrypoint=None,
        )
        runner = PythonSubmoduleRunner()
        with patch("app.runners.python_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, None)

        assert cmd == ["echo", "no-entrypoint"]


class TestPythonSubmodulePrepareWorkdir:
    def test_creates_workdir(self, tmp_path: Path) -> None:
        tool = _make_tool(source_reference=str(tmp_path))
        job = MagicMock()
        job.id = "job-123"
        runner = PythonSubmoduleRunner()
        with patch("app.runners.python_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            workdir = runner.prepare_workdir(job, tool)

        assert workdir.is_dir()

    def test_missing_source_reference_still_returns_workdir(
        self, tmp_path: Path
    ) -> None:
        tool = _make_tool(source_reference="/nonexistent/path")
        job = MagicMock()
        job.id = "job-456"
        runner = PythonSubmoduleRunner()
        with patch("app.runners.python_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            # Should log a warning but not raise
            workdir = runner.prepare_workdir(job, tool)

        assert workdir.is_dir()


class TestPythonSubmoduleCollectArtifacts:
    def test_collects_files_matching_pattern(self, tmp_path: Path) -> None:
        (tmp_path / "result.txt").write_text("output")
        (tmp_path / "debug.log").write_text("log")
        (tmp_path / "skip.bin").write_bytes(b"\x00")

        tool = _make_tool(artifact_rules_json={"patterns": ["*.txt", "*.log"]})
        job = MagicMock()
        job.tool_id = "tool-id"

        session = MagicMock(spec=Session)
        session.query.return_value.filter.return_value.first.return_value = tool

        with patch("sqlalchemy.orm.object_session", return_value=session):
            runner = PythonSubmoduleRunner()
            artifacts = runner.collect_artifacts(job, tmp_path)

        names = {p.name for p in artifacts}
        assert "result.txt" in names
        assert "debug.log" in names
        assert "skip.bin" not in names

    def test_collects_all_files_when_no_rules(self, tmp_path: Path) -> None:
        (tmp_path / "a.txt").write_text("a")
        (tmp_path / "b.csv").write_text("b")

        tool = _make_tool(artifact_rules_json=None)
        job = MagicMock()
        job.tool_id = "tool-id"

        session = MagicMock(spec=Session)
        session.query.return_value.filter.return_value.first.return_value = tool

        with patch("sqlalchemy.orm.object_session", return_value=session):
            runner = PythonSubmoduleRunner()
            artifacts = runner.collect_artifacts(job, tmp_path)

        names = {p.name for p in artifacts}
        assert "a.txt" in names
        assert "b.csv" in names

    def test_rules_as_dict_with_patterns_key(self, tmp_path: Path) -> None:
        (tmp_path / "out.csv").write_text("data")

        tool = _make_tool(artifact_rules_json={"patterns": ["*.csv"]})
        job = MagicMock()
        job.tool_id = "tool-id"

        session = MagicMock(spec=Session)
        session.query.return_value.filter.return_value.first.return_value = tool

        with patch("sqlalchemy.orm.object_session", return_value=session):
            runner = PythonSubmoduleRunner()
            artifacts = runner.collect_artifacts(job, tmp_path)

        assert any(p.name == "out.csv" for p in artifacts)

    def test_returns_empty_for_empty_workdir(self, tmp_path: Path) -> None:
        tool = _make_tool(artifact_rules_json={"patterns": ["*.txt"]})
        job = MagicMock()
        job.tool_id = "tool-id"

        session = MagicMock(spec=Session)
        session.query.return_value.filter.return_value.first.return_value = tool

        with patch("sqlalchemy.orm.object_session", return_value=session):
            runner = PythonSubmoduleRunner()
            artifacts = runner.collect_artifacts(job, tmp_path)

        assert artifacts == []


class TestPythonSubmoduleEnsureInstalled:
    def test_no_source_reference_is_noop(self) -> None:
        tool = _make_tool(source_reference=None)
        # Should silently return without calling pip
        PythonSubmoduleRunner.ensure_installed(tool)

    def test_missing_directory_raises(self) -> None:
        tool = _make_tool(source_reference="/nonexistent/submodule/path")
        with pytest.raises(FileNotFoundError, match="does not exist"):
            PythonSubmoduleRunner.ensure_installed(tool)

    def test_calls_pip_install_on_valid_source(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text('[project]\nname="x"')
        tool = _make_tool(source_reference=str(tmp_path))

        with patch("app.runners.python_submodule.subprocess.check_call") as mock_call:
            PythonSubmoduleRunner.ensure_installed(tool)

        mock_call.assert_called_once()
        call_args = mock_call.call_args[0][0]
        assert "-m" in call_args
        assert "pip" in call_args
        assert "install" in call_args
        assert "-e" in call_args


# ===========================================================================
# PythonPypiRunner
# ===========================================================================


class TestPythonPypiValidateConfig:
    def test_valid_with_package_name_and_template(self) -> None:
        tool = _make_tool(
            package_name="cowsay",
            default_command_template='python -m cowsay -t "${message}"',
        )
        problems = PythonPypiRunner.validate_config(tool)
        assert problems == []

    def test_valid_with_entrypoint_only(self) -> None:
        tool = _make_tool(
            entrypoint="cowsay",
        )
        problems = PythonPypiRunner.validate_config(tool)
        assert problems == []

    def test_missing_package_name_and_entrypoint(self) -> None:
        tool = _make_tool(
            package_name=None,
            entrypoint=None,
            default_command_template="echo hi",
        )
        problems = PythonPypiRunner.validate_config(tool)
        assert any("package_name" in p for p in problems)

    def test_missing_command_and_entrypoint(self) -> None:
        tool = _make_tool(
            package_name="somepkg",
            default_command_template=None,
            entrypoint=None,
        )
        problems = PythonPypiRunner.validate_config(tool)
        assert any("entrypoint" in p or "command_template" in p for p in problems)

    def test_all_missing_returns_two_problems(self) -> None:
        tool = _make_tool(
            package_name=None,
            entrypoint=None,
            default_command_template=None,
        )
        problems = PythonPypiRunner.validate_config(tool)
        assert len(problems) == 2


class TestPythonPypiRenderCommand:
    def test_renders_template_with_message(self) -> None:
        tool = _make_tool(
            package_name="cowsay",
            default_command_template='python -m cowsay -t "${message}"',
        )
        job_input = _make_job_input({"message": "hello world"})
        runner = PythonPypiRunner()
        with patch("app.runners.python_pypi.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, job_input)

        assert "python" in cmd
        assert "-m" in cmd
        assert "cowsay" in cmd

    def test_falls_back_to_entrypoint(self) -> None:
        tool = _make_tool(
            package_name="cowsay",
            default_command_template=None,
            entrypoint="python -m cowsay -t hello",
        )
        runner = PythonPypiRunner()
        with patch("app.runners.python_pypi.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, None)

        assert cmd == ["python", "-m", "cowsay", "-t", "hello"]

    def test_no_input_uses_none_gracefully(self) -> None:
        tool = _make_tool(
            package_name="cowsay",
            default_command_template='python -m cowsay -t "static"',
        )
        runner = PythonPypiRunner()
        with patch("app.runners.python_pypi.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, None)

        assert "python" in cmd


class TestPythonPypiPrepareWorkdir:
    def test_creates_workdir_when_package_importable(self, tmp_path: Path) -> None:
        tool = _make_tool(package_name="os")  # 'os' is always importable
        job = MagicMock()
        job.id = "job-pypi-1"
        runner = PythonPypiRunner()
        with patch("app.runners.python_pypi.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            workdir = runner.prepare_workdir(job, tool)

        assert workdir.is_dir()

    def test_calls_pip_install_when_not_importable(self, tmp_path: Path) -> None:
        tool = _make_tool(package_name="nonexistent_pkg_xyz", version="1.0.0")
        job = MagicMock()
        job.id = "job-pypi-2"
        runner = PythonPypiRunner()

        with patch("app.runners.python_pypi.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            with patch.object(
                PythonPypiRunner, "_is_importable", return_value=False
            ) as mock_importable:
                with patch.object(
                    PythonPypiRunner, "_pip_install"
                ) as mock_pip:
                    runner.prepare_workdir(job, tool)

        mock_importable.assert_called_once_with("nonexistent_pkg_xyz")
        mock_pip.assert_called_once_with("nonexistent_pkg_xyz", "1.0.0")

    def test_skips_install_when_no_package_name(self, tmp_path: Path) -> None:
        tool = _make_tool(package_name=None)
        job = MagicMock()
        job.id = "job-pypi-3"
        runner = PythonPypiRunner()

        with patch("app.runners.python_pypi.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            with patch.object(
                PythonPypiRunner, "_pip_install"
            ) as mock_pip:
                runner.prepare_workdir(job, tool)

        mock_pip.assert_not_called()


class TestPythonPypiIsImportable:
    def test_importable_stdlib_module(self) -> None:
        assert PythonPypiRunner._is_importable("os") is True
        assert PythonPypiRunner._is_importable("pathlib") is True

    def test_nonexistent_module(self) -> None:
        assert PythonPypiRunner._is_importable("_nonexistent_xyz_abc") is False


class TestPythonPypiPipInstall:
    def test_calls_pip_without_version(self) -> None:
        with patch("app.runners.python_pypi.subprocess.check_call") as mock_call:
            PythonPypiRunner._pip_install("somepkg")
        mock_call.assert_called_once()
        cmd = mock_call.call_args[0][0]
        assert "somepkg" in cmd
        assert "==" not in " ".join(cmd)

    def test_calls_pip_with_version(self) -> None:
        with patch("app.runners.python_pypi.subprocess.check_call") as mock_call:
            PythonPypiRunner._pip_install("somepkg", "2.3.4")
        cmd = mock_call.call_args[0][0]
        assert "somepkg==2.3.4" in cmd

    def test_collect_artifacts_with_dict_rules(self, tmp_path: Path) -> None:
        (tmp_path / "out.txt").write_text("data")

        tool = _make_tool(artifact_rules_json={"patterns": ["*.txt"]})
        job = MagicMock()
        job.tool_id = "tool-id"

        session = MagicMock(spec=Session)
        session.query.return_value.filter.return_value.first.return_value = tool

        with patch("sqlalchemy.orm.object_session", return_value=session):
            runner = PythonPypiRunner()
            artifacts = runner.collect_artifacts(job, tmp_path)

        assert any(p.name == "out.txt" for p in artifacts)


# ===========================================================================
# CppSubmoduleRunner
# ===========================================================================


class TestCppSubmoduleValidateConfig:
    def test_valid_config(self) -> None:
        tool = _make_tool(
            source_reference="/src/wordcount",
            executable_path="/src/wordcount/build/wordcount",
        )
        problems = CppSubmoduleRunner.validate_config(tool)
        assert problems == []

    def test_missing_source_reference(self) -> None:
        tool = _make_tool(
            source_reference=None,
            executable_path="/build/bin",
        )
        problems = CppSubmoduleRunner.validate_config(tool)
        assert any("source_reference" in p for p in problems)

    def test_missing_executable_path(self) -> None:
        tool = _make_tool(
            source_reference="/src",
            executable_path=None,
        )
        problems = CppSubmoduleRunner.validate_config(tool)
        assert any("executable_path" in p for p in problems)

    def test_both_missing_returns_two_problems(self) -> None:
        tool = _make_tool(
            source_reference=None,
            executable_path=None,
        )
        problems = CppSubmoduleRunner.validate_config(tool)
        assert len(problems) == 2


class TestCppSubmoduleRenderCommand:
    def test_renders_template_with_executable_and_input(self) -> None:
        tool = _make_tool(
            source_reference="/src",
            executable_path="/src/build/wordcount",
            default_command_template="${executable} ${input_file}",
        )
        job_input = _make_job_input({"input_file": "/data/sample.txt"})
        runner = CppSubmoduleRunner()
        with patch("app.runners.cpp_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, job_input)

        assert cmd[0] == "/src/build/wordcount"
        assert "/data/sample.txt" in cmd

    def test_no_template_falls_back_to_executable_path(self) -> None:
        tool = _make_tool(
            source_reference="/src",
            executable_path="/usr/local/bin/mytool",
            default_command_template=None,
        )
        runner = CppSubmoduleRunner()
        with patch("app.runners.cpp_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, None)

        assert cmd == ["/usr/local/bin/mytool"]

    def test_executable_is_resolved_to_absolute(self, tmp_path: Path) -> None:
        exe = tmp_path / "mytool"
        exe.write_bytes(b"ELF")
        tool = _make_tool(
            source_reference=str(tmp_path),
            executable_path=str(exe),
            default_command_template="${executable}",
        )
        runner = CppSubmoduleRunner()
        with patch("app.runners.cpp_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, None)

        # Resolved to absolute path
        assert Path(cmd[0]).is_absolute()


class TestCppSubmodulePrepareWorkdir:
    def test_creates_workdir_when_executable_exists(
        self, tmp_path: Path
    ) -> None:
        exe = tmp_path / "wordcount"
        exe.write_bytes(b"ELF")

        tool = _make_tool(
            source_reference=str(tmp_path),
            executable_path=str(exe),
        )
        job = MagicMock()
        job.id = "job-cpp-sub-1"
        runner = CppSubmoduleRunner()

        with patch("app.runners.cpp_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            workdir = runner.prepare_workdir(job, tool)

        assert workdir.is_dir()

    def test_triggers_build_when_executable_missing(
        self, tmp_path: Path
    ) -> None:
        tool = _make_tool(
            source_reference=str(tmp_path),
            executable_path=str(tmp_path / "build" / "wordcount"),
        )
        job = MagicMock()
        job.id = "job-cpp-sub-2"
        runner = CppSubmoduleRunner()

        with patch("app.runners.cpp_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            with patch.object(CppSubmoduleRunner, "_build") as mock_build:
                runner.prepare_workdir(job, tool)

        mock_build.assert_called_once_with(tool)

    def test_no_executable_path_skips_build(self, tmp_path: Path) -> None:
        tool = _make_tool(
            source_reference=str(tmp_path),
            executable_path=None,
        )
        job = MagicMock()
        job.id = "job-cpp-sub-3"
        runner = CppSubmoduleRunner()

        with patch("app.runners.cpp_submodule.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            with patch.object(CppSubmoduleRunner, "_build") as mock_build:
                runner.prepare_workdir(job, tool)

        mock_build.assert_not_called()


class TestCppSubmoduleBuild:
    def test_raises_when_no_source_reference(self) -> None:
        tool = _make_tool(source_reference=None)
        with pytest.raises(FileNotFoundError, match="No source_reference"):
            CppSubmoduleRunner._build(tool)

    def test_raises_when_source_dir_missing(self) -> None:
        tool = _make_tool(source_reference="/nonexistent/cpp/src")
        with pytest.raises(FileNotFoundError, match="does not exist"):
            CppSubmoduleRunner._build(tool)

    def test_calls_cmake_and_make(self, tmp_path: Path) -> None:
        tool = _make_tool(source_reference=str(tmp_path))
        with patch("app.runners.cpp_submodule.subprocess.check_call") as mock_call:
            CppSubmoduleRunner._build(tool)

        assert mock_call.call_count == 2
        cmds = [mock_call.call_args_list[i][0][0] for i in range(2)]
        assert cmds[0] == ["cmake", ".."]
        assert cmds[1] == ["make"]

    def test_build_dir_created(self, tmp_path: Path) -> None:
        tool = _make_tool(source_reference=str(tmp_path))
        with patch("app.runners.cpp_submodule.subprocess.check_call"):
            CppSubmoduleRunner._build(tool)

        assert (tmp_path / "build").is_dir()


class TestCppSubmoduleCollectArtifacts:
    def test_collects_output_matching_pattern(self, tmp_path: Path) -> None:
        (tmp_path / "output.txt").write_text("line_count: 5")
        (tmp_path / "ignored.bin").write_bytes(b"\x00")

        tool = _make_tool(artifact_rules_json={"patterns": ["*.txt"]})
        job = MagicMock()
        job.tool_id = "tool-id"

        session = MagicMock(spec=Session)
        session.query.return_value.filter.return_value.first.return_value = tool

        with patch("sqlalchemy.orm.object_session", return_value=session):
            runner = CppSubmoduleRunner()
            artifacts = runner.collect_artifacts(job, tmp_path)

        names = {p.name for p in artifacts}
        assert "output.txt" in names
        assert "ignored.bin" not in names


# ===========================================================================
# CppBinaryRunner
# ===========================================================================


class TestCppBinaryValidateConfig:
    def test_valid_config(self, tmp_path: Path) -> None:
        exe = tmp_path / "mybinary"
        exe.write_bytes(b"ELF")
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

        tool = _make_tool(executable_path=str(exe))
        problems = CppBinaryRunner.validate_config(tool)
        assert problems == []

    def test_missing_executable_path(self) -> None:
        tool = _make_tool(executable_path=None)
        problems = CppBinaryRunner.validate_config(tool)
        assert len(problems) == 1
        assert "executable_path" in problems[0]

    def test_executable_path_not_found(self, tmp_path: Path) -> None:
        tool = _make_tool(executable_path=str(tmp_path / "nonexistent"))
        problems = CppBinaryRunner.validate_config(tool)
        assert len(problems) == 1
        assert "not found" in problems[0].lower()

    def test_executable_not_runnable(self, tmp_path: Path) -> None:
        exe = tmp_path / "notexec"
        exe.write_bytes(b"data")
        exe.chmod(0o644)

        tool = _make_tool(executable_path=str(exe))
        problems = CppBinaryRunner.validate_config(tool)
        assert len(problems) == 1
        assert "not runnable" in problems[0].lower() or "execute permission" in problems[0].lower()


class TestCppBinaryRenderCommand:
    def test_renders_template_with_executable(self) -> None:
        tool = _make_tool(
            executable_path="/usr/bin/wc",
            default_command_template="${executable} ${input_file}",
        )
        job_input = _make_job_input({"input_file": "/data/sample.txt"})
        runner = CppBinaryRunner()
        with patch("app.runners.cpp_binary.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, job_input)

        assert cmd[0] == "/usr/bin/wc"
        assert "/data/sample.txt" in cmd

    def test_no_template_falls_back_to_executable(self) -> None:
        tool = _make_tool(
            executable_path="/usr/bin/wc",
            default_command_template=None,
        )
        runner = CppBinaryRunner()
        with patch("app.runners.cpp_binary.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, None)

        assert cmd == ["/usr/bin/wc"]

    def test_no_executable_path_falls_back_to_echo(self) -> None:
        tool = _make_tool(
            executable_path=None,
            default_command_template=None,
        )
        runner = CppBinaryRunner()
        with patch("app.runners.cpp_binary.settings") as mock_settings:
            mock_settings.artifact_storage_root = "/storage"
            cmd = runner.render_command(tool, None)

        assert cmd == ["echo"]


class TestCppBinaryPrepareWorkdir:
    def test_creates_workdir_for_valid_executable(self, tmp_path: Path) -> None:
        exe = tmp_path / "mybinary"
        exe.write_bytes(b"ELF")
        # Mark executable
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

        tool = _make_tool(executable_path=str(exe))
        job = MagicMock()
        job.id = "job-cpp-bin-1"
        runner = CppBinaryRunner()

        with patch("app.runners.cpp_binary.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            workdir = runner.prepare_workdir(job, tool)

        assert workdir.is_dir()

    def test_raises_when_executable_missing(self, tmp_path: Path) -> None:
        tool = _make_tool(executable_path=str(tmp_path / "nonexistent"))
        job = MagicMock()
        job.id = "job-cpp-bin-2"
        runner = CppBinaryRunner()

        with patch("app.runners.cpp_binary.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            with pytest.raises(FileNotFoundError, match="Executable not found"):
                runner.prepare_workdir(job, tool)

    def test_raises_when_not_executable(self, tmp_path: Path) -> None:
        exe = tmp_path / "notexec"
        exe.write_bytes(b"data")
        # Remove execute permission
        exe.chmod(0o644)

        tool = _make_tool(executable_path=str(exe))
        job = MagicMock()
        job.id = "job-cpp-bin-3"
        runner = CppBinaryRunner()

        with patch("app.runners.cpp_binary.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            with pytest.raises(PermissionError, match="not runnable"):
                runner.prepare_workdir(job, tool)

    def test_raises_when_no_executable_path(self, tmp_path: Path) -> None:
        tool = _make_tool(executable_path=None)
        job = MagicMock()
        job.id = "job-cpp-bin-4"
        runner = CppBinaryRunner()

        with patch("app.runners.cpp_binary.settings") as mock_settings:
            mock_settings.artifact_storage_root = str(tmp_path / "storage")
            with pytest.raises(ValueError, match="No executable_path"):
                runner.prepare_workdir(job, tool)


class TestCppBinaryCollectArtifacts:
    def test_collects_all_files_without_rules(self, tmp_path: Path) -> None:
        (tmp_path / "output.txt").write_text("lines: 5")
        (tmp_path / "metrics.json").write_text("{}")

        tool = _make_tool(artifact_rules_json=None)
        job = MagicMock()
        job.tool_id = "tool-id"

        session = MagicMock(spec=Session)
        session.query.return_value.filter.return_value.first.return_value = tool

        with patch("sqlalchemy.orm.object_session", return_value=session):
            runner = CppBinaryRunner()
            artifacts = runner.collect_artifacts(job, tmp_path)

        names = {p.name for p in artifacts}
        assert "output.txt" in names
        assert "metrics.json" in names

    def test_collects_only_matching_files(self, tmp_path: Path) -> None:
        (tmp_path / "result.txt").write_text("ok")
        (tmp_path / "debug.log").write_text("log")
        (tmp_path / "binary.bin").write_bytes(b"\x00")

        tool = _make_tool(artifact_rules_json={"patterns": ["*.txt"]})
        job = MagicMock()
        job.tool_id = "tool-id"

        session = MagicMock(spec=Session)
        session.query.return_value.filter.return_value.first.return_value = tool

        with patch("sqlalchemy.orm.object_session", return_value=session):
            runner = CppBinaryRunner()
            artifacts = runner.collect_artifacts(job, tmp_path)

        names = {p.name for p in artifacts}
        assert "result.txt" in names
        assert "debug.log" not in names
        assert "binary.bin" not in names


# ===========================================================================
# Cross-adapter: runner.execute() delegates to run()
# ===========================================================================


class TestExecuteDelegatesToRun:
    """Verify that all four runner.execute() implementations call self.run()."""

    @pytest.mark.parametrize(
        "runner_cls",
        [
            PythonSubmoduleRunner,
            PythonPypiRunner,
            CppSubmoduleRunner,
            CppBinaryRunner,
        ],
    )
    def test_execute_calls_run(self, runner_cls) -> None:
        runner = runner_cls()
        with patch.object(runner, "run") as mock_run:
            runner.execute("job-id-123", "sqlite://")
        mock_run.assert_called_once_with("job-id-123", "sqlite://")
