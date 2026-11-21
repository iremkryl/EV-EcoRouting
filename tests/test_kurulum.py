import evroute
from evroute.dizinler import PROJECT_ROOT


def test_import_and_version():
    assert evroute.__version__


def test_project_root_has_pyproject():
    assert (PROJECT_ROOT / "pyproject.toml").exists()
