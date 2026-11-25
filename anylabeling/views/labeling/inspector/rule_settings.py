"""Persist Inspector rule settings independently for each annotation root."""

from PyQt6 import QtCore

from anylabeling.services.inspection.configuration import RuleConfiguration

from .results import project_key


class ProjectRuleStore:
    """Read and write the current project's configuration through QSettings."""

    def __init__(self, settings, root, catalog):
        self._settings = settings
        self._key = f"inspector/rules/{project_key(root)}"
        self._catalog = catalog

    def load(self):
        """Return saved settings if present and validate against the catalog."""
        data = self._settings.value(self._key)
        return (
            None
            if data is None
            else RuleConfiguration.from_yaml(self._catalog, data)
        )

    def save(self, configuration):
        """Persist validated settings and report storage errors to the panel."""
        previous = self._settings.value(self._key)
        self._settings.setValue(self._key, configuration.to_yaml())
        self._settings.sync()
        if self._settings.status() != QtCore.QSettings.Status.NoError:
            if previous is None:
                self._settings.remove(self._key)
            else:
                self._settings.setValue(self._key, previous)
            raise OSError("Could not save project rule settings.")
