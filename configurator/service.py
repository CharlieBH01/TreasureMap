"""Configurator orchestration — the entry points a frontend calls.

configure_facade: all-fixed -> characteristics; any range -> a decision flag
('optimisation_required') so the frontend can ask the user whether to optimise.
optimise_facade: runs the GA over the ranged parameters (separate call, made
after the user confirms).
"""
from configurator.calculator import calculate_characteristics
from configurator.config import FacadeConfig
from configurator.parameters import get_spec


def configure_facade(config: FacadeConfig) -> dict:
    """Evaluate a configuration: direct calculation if every parameter is
    fixed, otherwise a flag telling the frontend optimisation is needed."""
    if config.is_all_fixed():
        result = calculate_characteristics(config.fixed_values(),
                                           targets=config.resolved_targets())
        return {"status": "calculated", **result}
    return {
        "status": "optimisation_required",
        "message": "One or more parameters are set as ranges. "
                   "Run optimisation to search for the best trade-offs?",
        "ranged_parameters": [
            {"key": k, "label": get_spec(k).label, "units": get_spec(k).units}
            for k in config.ranged_keys()
        ],
    }


def optimise_facade(config: FacadeConfig, log_path: str = "ga_log.csv",
                    progress=None, should_stop=None) -> dict:
    """Run the GA over the config's ranged parameters. Falls back to a direct
    calculation if everything is fixed."""
    if config.is_all_fixed():
        return configure_facade(config)
    # Imported here so the configurator package stays importable without DEAP
    import GeneticAlgorithms.GA as GA
    return GA.run(config, log_path=log_path, progress=progress,
                  should_stop=should_stop)
