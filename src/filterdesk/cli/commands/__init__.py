"""CLI command registry."""

from __future__ import annotations

import argparse
from collections.abc import Callable

from filterdesk.cli.commands import analysis, calculators, core, networks, systems

Handler = Callable[[argparse.Namespace], int]

HANDLERS: dict[str, Handler] = {
    "air-coil": calculators.run_air_coil,
    "analyze": core.run_analyze,
    "attenuator": calculators.run_attenuator,
    "band-diplexer": systems.run_band_diplexer,
    "bands": core.run_bands,
    "cavity": networks.run_cavity,
    "cavity-calibrate": networks.run_cavity_calibrate,
    "circulator": networks.run_circulator,
    "coax-stub": calculators.run_coax_stub,
    "compare": core.run_compare,
    "component-compare": networks.run_component_compare,
    "component-curve": networks.run_component_curve,
    "components": networks.run_components,
    "coupled-line": networks.run_coupled_line,
    "diplexer": systems.run_diplexer,
    "distributed": core.run_distributed,
    "duplexer": systems.run_duplexer,
    "estimate-order": core.run_estimate_order,
    "gui": core.run_gui_command,
    "isolator": networks.run_circulator,
    "match": calculators.run_match,
    "microstrip": calculators.run_microstrip,
    "mixed-mode": networks.run_mixed_mode,
    "montecarlo": analysis.run_montecarlo,
    "multiplexer": systems.run_multiplexer,
    "network": networks.run_network,
    "optimize": analysis.run_optimize,
    "qwt": calculators.run_microstrip,
    "sensitivity": analysis.run_sensitivity,
    "snap": core.run_snap,
    "stub": calculators.run_microstrip,
    "sweep": analysis.run_sweep,
    "synthesize": core.run_synthesize,
    "to-csv": core.run_to_csv,
    "toroid": calculators.run_toroid,
    "touchstone-info": networks.run_touchstone_info,
    "transformer": calculators.run_transformer,
    "triplexer": systems.run_triplexer,
    "tune-vna": networks.run_tune_vna,
}

__all__ = ["HANDLERS"]
