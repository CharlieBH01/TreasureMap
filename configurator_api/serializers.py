"""JSON <-> domain translation helpers (plain functions, no DRF)."""
import json

from configurator.parameters import PARAMETERS, ConfigError, ParamSpec
from configurator.config import FacadeConfig


def parse_json_body(request) -> dict:
    """Decode a JSON request body; raise ConfigError on malformed input."""
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Request body is not valid JSON: {exc}")
    if not isinstance(payload, dict):
        raise ConfigError("Request body must be a JSON object")
    return payload


def config_from_request(request) -> FacadeConfig:
    return FacadeConfig.from_json(parse_json_body(request))


def spec_to_json(spec: ParamSpec) -> dict:
    return {
        "key": spec.key,
        "label": spec.label,
        "type": spec.vtype,
        "default": spec.default,
        "units": spec.units,
        "lo": spec.lo,
        "hi": spec.hi,
        "choices": list(spec.choices) if spec.choices else None,
        "rangeable": spec.rangeable,
        "optional": spec.optional,
        "group": spec.group,
    }


def registry_to_json() -> list[dict]:
    return [spec_to_json(p) for p in PARAMETERS]
