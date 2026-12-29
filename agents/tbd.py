"""TBD placeholder agents for modalities not yet implemented in this iteration."""

from __future__ import annotations

import pandas as pd

from .base import ModalAgent


class _TBDAgent(ModalAgent):
    status = "TBD"

    def load(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        raise NotImplementedError(f"{self.modality} agent is TBD in this milestone.")


class ScRNAAgent(_TBDAgent):
    modality = "scrna"
    model_version = "TBD"


class SpatialAgent(_TBDAgent):
    modality = "spatial"
    model_version = "TBD"


class IHCAgent(_TBDAgent):
    modality = "ihc"
    model_version = "TBD"


class WGSAgent(_TBDAgent):
    modality = "wgs"
    model_version = "TBD"
