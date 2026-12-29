"""Modal agents: Clinical and Physiology implemented; other modalities TBD."""

from .base import ModalAgent
from .clinical import ClinicalAgent
from .physiology import PhysiologyAgent
from .tbd import IHCAgent, ScRNAAgent, SpatialAgent, WGSAgent

__all__ = [
    "ModalAgent",
    "ClinicalAgent",
    "PhysiologyAgent",
    "ScRNAAgent",
    "SpatialAgent",
    "IHCAgent",
    "WGSAgent",
]
