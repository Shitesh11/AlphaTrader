import json
from pathlib import Path


class FrameworkLoader:
    """
    Loads AlphaTrader framework configurations.

    Framework versions are intentionally externalized so the
    intelligence layer can evolve without changing the loader.
    """

    def __init__(self):
        self.framework = None
        self.version = None

    @property
    def config_dir(self) -> Path:
        return (
            Path(__file__).parent.parent / "config"
        )

    def available_versions(self) -> list[str]:
        """Return framework versions that have config files."""
        versions = []

        for path in sorted(
            self.config_dir.glob("framework_v*.json")
        ):
            versions.append(
                path.stem.replace("framework_", "")
            )

        return versions

    def load(self, version: str) -> dict:
        """
        Load an explicitly requested framework version.

        Never silently falls back to an older framework.
        """
        file = (
            self.config_dir
            / f"framework_{version}.json"
        )

        if not file.exists():
            available = self.available_versions()

            raise FileNotFoundError(
                f"Framework configuration '{version}' "
                f"is not implemented. "
                f"Available configurations: {available}"
            )

        with open(file, "r") as f:
            self.framework = json.load(f)

        self.version = version
        return self.framework
