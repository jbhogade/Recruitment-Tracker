# ==========================================================================
# File : tracker/logging_utils.py
# What : One rotating log file for the portal, kept inside the data folder
#        (<data folder>/logs/portal.log). The folder follows settings.DATA_DIR,
#        so the self-check writes to its temporary folder and never to the real
#        candidates folder. Errors and security warnings are kept when the
#        friendly error pages hide the technical detail.
# ==========================================================================

#-------------- Start Code for Data-folder log handler -----------------
import logging.handlers
import os
from pathlib import Path


class DataFolderFileHandler(logging.handlers.RotatingFileHandler):
    """Rotating log file whose address follows settings.DATA_DIR at write time."""

    def __init__(self, *args, data_folder="logs", file_name="portal.log", **kwargs):
        self.data_folder = data_folder
        self.file_name = file_name
        kwargs.setdefault("delay", True)
        kwargs.setdefault("encoding", "utf-8")
        super().__init__(*args, filename=os.devnull, **kwargs)

    def _target(self):
        from django.conf import settings
        folder = Path(settings.DATA_DIR) / self.data_folder
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass                                   # the handler reports a write problem itself
        return str(folder / self.file_name)

    def emit(self, record):
        target = self._target()
        # Reopen when the data folder changed or when the log file was removed
        # (the self-check empties its temporary folder between sections).
        if target != self.baseFilename or (self.stream is not None and not os.path.exists(self.baseFilename)):
            self.baseFilename = target
            if self.stream is not None:
                try:
                    self.stream.close()
                except OSError:
                    pass
                self.stream = None
        super().emit(record)
#-------------- End of the code ------------------------------
