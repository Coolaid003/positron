#
# Copyright (C) 2026 Posit Software, PBC. All rights reserved.
# Licensed under the Elastic License 2.0. See LICENSE.txt for license information.
#

from typing import Generator

import matplotlib
import pytest

from positron.extensions.matplotlib_defaults import MatplotlibDefaultsManager
from positron.session_mode import SessionMode

from ..utils import run_with_metadata


def test_load_and_unload_extension(shell):
    shell.extension_manager.load_extension("positron.extensions.matplotlib_defaults")
    assert "positron.extensions.matplotlib_defaults" in shell.extension_manager.loaded

    sizing = shell.matplotlib_defaults
    assert sizing.pre_run_cell in shell.events.callbacks["pre_run_cell"]
    assert sizing.post_run_cell in shell.events.callbacks["post_run_cell"]

    shell.extension_manager.unload_extension("positron.extensions.matplotlib_defaults")
    assert sizing.pre_run_cell not in shell.events.callbacks["pre_run_cell"]
    assert sizing.post_run_cell not in shell.events.callbacks["post_run_cell"]
    assert not hasattr(shell, "matplotlib_defaults")


@pytest.fixture(autouse=True)
def matplotlib_defaults(shell) -> Generator[MatplotlibDefaultsManager]:
    shell.extension_manager.load_extension("positron.extensions.matplotlib_defaults")
    yield shell.matplotlib_defaults
    shell.extension_manager.unload_extension("positron.extensions.matplotlib_defaults")


@pytest.fixture(autouse=True)
def _setup(shell, monkeypatch):
    # Configure the shell to match the notebook environment.
    shell.run_cell("%matplotlib inline")
    monkeypatch.setattr(shell, "session_mode", SessionMode.NOTEBOOK)


def _default_figure_size():
    """Matplotlib's default figure size in inches."""
    return tuple(matplotlib.rcParamsDefault["figure.figsize"])


def _figure_size(shell, name: str):
    """The size of a figure in the shell's user_ns."""
    fig = shell.user_ns[name]
    return tuple(float(x) for x in fig.get_size_inches())


# NOTE: An important case that we can't easily cover is when matplotlib is imported
#       in the same cell as a figure is created. Since our tests use an in-process
#       kernel that shares sys.modules with the test runner, where matplotlib is
#       already imported. Tested manually for now.


def test_matplotlib_already_imported(shell):
    """A figure made after matplotlib was imported in an earlier cell is resized."""
    shell.run_cell("import matplotlib.pyplot as plt").raise_error()
    run_with_metadata(
        shell,
        "fig, ax = plt.subplots()\nax.plot([0, 1], [0, 1])",
        {"fig-width": 8, "fig-height": 4},
    )

    assert _figure_size(shell, "fig") == (8, 4)


def test_explicit_figsize_wins(shell):
    """An explicit figsize in the cell beats the pending default (rule 2)."""
    run_with_metadata(
        shell,
        "import matplotlib.pyplot as plt\nfig, ax = plt.subplots(figsize=(1, 1))\nax.plot([0, 1], [0, 1])",
        {"fig-width": 8, "fig-height": 4},
    )

    assert _figure_size(shell, "fig") == (1, 1)


def test_no_leak_to_later_cell(shell):
    """A sized cell does not leak into a later unsized cell (rule 4)."""
    run_with_metadata(
        shell,
        "import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([0, 1], [0, 1])",
        {"fig-width": 8, "fig-height": 4},
    )

    shell.run_cell("fig, ax = plt.subplots()\nax.plot([0, 1], [0, 1])").raise_error()

    assert _figure_size(shell, "fig") == _default_figure_size()


def test_lone_dimension_is_noop(shell):
    """A lone fig-width leaves the figure at the default size (rule 3)."""
    run_with_metadata(
        shell,
        "import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([0, 1], [0, 1])",
        {"fig-width": 8},
    )

    assert _figure_size(shell, "fig") == _default_figure_size()


def test_zero_dimension_is_noop(shell):
    """A non-positive dimension leaves the figure at the default size (rule 3)."""
    run_with_metadata(
        shell,
        "import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([0, 1], [0, 1])",
        {"fig-width": 0, "fig-height": 4},
    )

    assert _figure_size(shell, "fig") == _default_figure_size()
