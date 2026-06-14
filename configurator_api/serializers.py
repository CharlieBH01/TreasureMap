"""JSON <-> domain translation helpers (plain functions, no DRF)."""
import json

from configurator.facade_types import FACADE_TYPES, GROUPS, FacadeType, GroupSpec
from configurator.parameters import BUILDUP_LAYERS, PARAMETERS, ConfigError, ParamSpec
from configurator.sections import SECTIONS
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
        "choice_labels": list(spec.choice_labels) if spec.choice_labels else None,
        "rangeable": spec.rangeable,
        "optional": spec.optional,
        "group": spec.group,
    }


def registry_to_json() -> list[dict]:
    return [spec_to_json(p) for p in PARAMETERS]


def group_to_json(group: GroupSpec) -> dict:
    return {"key": group.key, "label": group.label}


def facade_type_to_json(ftype: FacadeType) -> dict:
    return {
        "key": ftype.key,
        "label": ftype.label,
        "description": ftype.description,
        "groups": list(ftype.groups),
        "overrides": ftype.overrides,
    }


def full_registry_to_json() -> dict:
    """Everything the frontend needs to build the configurator form."""
    from configurator import constants as C
    return {
        "facade_types": [facade_type_to_json(t) for t in FACADE_TYPES],
        "groups": [group_to_json(g) for g in GROUPS],
        "parameters": registry_to_json(),
        "sections": SECTIONS,
        "buildup_layers": BUILDUP_LAYERS,
        "targets": {"U_total": C.LIMIT_U_TOTAL, "I_Util": C.LIMIT_I_UTIL, "EC": C.LIMIT_EC},
    }
