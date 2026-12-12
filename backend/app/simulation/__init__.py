"""Deterministic simulated operations environment used by the MVP (Roadmap Stage 1)."""

from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.simulation.environment import Scenario, SimulatedOperationsEnvironment

__all__ = ["Scenario", "SimulatedOperationsEnvironment", "get_simulated_environment"]


@lru_cache(maxsize=1)
def get_simulated_environment() -> SimulatedOperationsEnvironment:
    """Process-wide simulator instance, configured by ``SIMULATION_SCENARIO``."""
    return SimulatedOperationsEnvironment(Scenario(get_settings().simulation_scenario))
