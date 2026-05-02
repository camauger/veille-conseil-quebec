# Paquet Veille Conseil Québec — ingestion et analyse des sommaires décisionnels GPD.
from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("veille-conseil-quebec")
except PackageNotFoundError:
    __version__ = "0.0.0"
