"""Read-only connectors for electronic lab notebooks and LIMS with REST APIs.

Importing this package registers each connector as a source ``type`` (see ``harness.yaml``). Benchling
lives in :mod:`bioharness.data.sources` because it is a SQL warehouse, not a REST API.
"""

from . import cdd_vault, elabftw, labarchives, labguru, openbis, rspace, scinote, signals  # noqa: F401
from .base import ElnConnector  # noqa: F401


def api_types() -> list[str]:
    from ..sources import REGISTRY

    return sorted(k for k, v in REGISTRY.items() if getattr(v, "api", False))
