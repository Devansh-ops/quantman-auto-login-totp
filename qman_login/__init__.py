"""Quantman Auto Login package."""
from importlib.metadata import version, PackageNotFoundError

try:
    __version__ = version("quantman-auto-login")
except PackageNotFoundError:
    # Running from source without installation
    __version__ = "0.0.0"

__all__ = ["__version__"]
