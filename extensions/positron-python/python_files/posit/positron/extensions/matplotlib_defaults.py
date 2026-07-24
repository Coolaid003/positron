#
# Copyright (C) 2026 Posit Software, PBC. All rights reserved.
# Licensed under the Elastic License 2.0. See LICENSE.txt for license information.
#

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from ..execute_request import PositronExecuteRequest
from ..session_mode import SessionMode

if TYPE_CHECKING:
    from IPython.core.interactiveshell import ExecutionInfo, ExecutionResult

    from ..positron_ipkernel import PositronShell

logger = logging.getLogger(__name__)


class MatplotlibDefaultsManager:
    """Manages matplotlib defaults given per-execution options."""

    def __init__(self, shell: PositronShell) -> None:
        self._shell = shell

        # The original figure size to restore after the cell has run.
        self._saved_figsize: object | None = None

    def pre_run_cell(self, _info: ExecutionInfo) -> None:
        # Only handle notebook sessions.
        if self._shell.session_mode != SessionMode.NOTEBOOK:
            return

        # Get the Positron execution request.
        parent = self._shell.kernel.get_parent("shell")
        meta = PositronExecuteRequest.from_message(parent)

        # If no figure size is requested, nothing to do.
        if meta.figure_size is None:
            return

        try:
            # If a figure size is requested, eagerly import matplotlib even if the user
            # had not imported it. We assume that if the user is setting a custom figure size,
            # they probably intend to use matplotlib.
            #
            # This is simpler than trying to update the figure size on import or just before
            # the figure is displayed (e.g. in a display formatter).
            import matplotlib
        except ModuleNotFoundError:
            # Matplotlib is not installed, nothing to do.
            return

        # Update the default figure size.
        self._saved_figsize = matplotlib.rcParams["figure.figsize"]
        matplotlib.rcParams["figure.figsize"] = meta.figure_size

    def post_run_cell(self, _result: ExecutionResult) -> None:
        # If we did not save a figure size, nothing to do.
        if self._saved_figsize is None:
            return

        # Matplotlib must already have been imported in pre_run_cell.
        import matplotlib

        # Restore the saved figure size.
        matplotlib.rcParams["figure.figsize"] = self._saved_figsize
        self._saved_figsize = None


def load_ipython_extension(shell: PositronShell) -> None:
    manager = MatplotlibDefaultsManager(shell)
    shell.events.register("pre_run_cell", manager.pre_run_cell)
    shell.events.register("post_run_cell", manager.post_run_cell)
    shell.matplotlib_defaults = manager


def unload_ipython_extension(shell: PositronShell) -> None:
    manager = shell.matplotlib_defaults
    shell.events.unregister("pre_run_cell", manager.pre_run_cell)
    shell.events.unregister("post_run_cell", manager.post_run_cell)
    del shell.matplotlib_defaults
