"""Backward-compatible GUI dialog imports.

The implementation lives in :mod:`filterdesk.gui.dialogs` by domain.
"""

from __future__ import annotations

from filterdesk.gui.dialogs.calculators import (
    AttenuatorDialog,
    BandFilterWizardDialog,
    CoaxStubDialog,
    DesignSweepDialog,
    DesignSweepResultDialog,
    DistributedSynthesisDialog,
    MatchingDialog,
    MicrostripDialog,
    MonteCarloDialog,
    NonIdealDialog,
    OptimizeDialog,
    ParasiticDialog,
    SensitivityDialog,
    SnapDialog,
)
from filterdesk.gui.dialogs.common import (
    ConfidenceBadge,
    ConfidenceDialog,
    ConfidenceStrip,
    EngineeringLineEdit,
)
from filterdesk.gui.dialogs.magnetics import (
    CoilCalculatorDialog,
    TransformerDialog,
)
from filterdesk.gui.dialogs.measurements import (
    FourPortMixedModeDialog,
    MeasurementDetailsDialog,
    VnaTuningDialog,
)
from filterdesk.gui.dialogs.reports import (
    BuildSheetDialog,
    BuildSheetGroupDialog,
    ComponentLibraryDialog,
    ModelComparisonDialog,
    PartAssignmentDialog,
)
from filterdesk.gui.dialogs.systems_analysis import (
    SystemCompareDialog,
    SystemMonteCarloDialog,
    SystemParasiticsDialog,
    SystemSensitivityDialog,
)
from filterdesk.gui.dialogs.systems_design import (
    DiplexerDialog,
)

__all__ = [
    "EngineeringLineEdit",
    "ConfidenceBadge",
    "ConfidenceStrip",
    "ConfidenceDialog",
    "SnapDialog",
    "NonIdealDialog",
    "ParasiticDialog",
    "MonteCarloDialog",
    "OptimizeDialog",
    "SensitivityDialog",
    "AttenuatorDialog",
    "MatchingDialog",
    "DesignSweepDialog",
    "DesignSweepResultDialog",
    "MicrostripDialog",
    "CoaxStubDialog",
    "DistributedSynthesisDialog",
    "BandFilterWizardDialog",
    "CoilCalculatorDialog",
    "TransformerDialog",
    "VnaTuningDialog",
    "MeasurementDetailsDialog",
    "FourPortMixedModeDialog",
    "BuildSheetDialog",
    "BuildSheetGroupDialog",
    "PartAssignmentDialog",
    "ComponentLibraryDialog",
    "ModelComparisonDialog",
    "SystemMonteCarloDialog",
    "SystemCompareDialog",
    "SystemSensitivityDialog",
    "SystemParasiticsDialog",
    "DiplexerDialog",
]
