from typing import TYPE_CHECKING, Any

from flag_engine.engine import ContextValue
from flag_engine.result.types import FlagResult

if TYPE_CHECKING:
    from edge_proxy.models import TraitModel

CONTROL_VARIANT_KEY = "control"


def map_flag_result_to_response_data(
    flag_result: FlagResult[Any],
    feature_types: dict[int, str] | None = None,
) -> dict[str, Any]:
    feature_id = flag_result.get("metadata", {}).get("id")
    feature_type = (feature_types or {}).get(feature_id, "STANDARD")
    return {
        "feature": {
            "id": feature_id,
            "name": flag_result["name"],
            "type": feature_type,
        },
        "enabled": flag_result["enabled"],
        "feature_state_value": flag_result["value"],
        "reason": flag_result["reason"],
    }


def map_flag_results_to_response_data(
    flag_results: list[FlagResult[Any]],
    feature_types: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    return [
        map_flag_result_to_response_data(flag_result, feature_types)
        for flag_result in flag_results
    ]


def map_flag_result_to_identity_response_data(
    flag_result: FlagResult[Any],
    feature_types: dict[int, str] | None = None,
) -> dict[str, Any]:
    response_data = map_flag_result_to_response_data(flag_result, feature_types)
    response_data["variant"] = _get_variant(
        flag_result, response_data["feature"]["type"]
    )
    if experiment := flag_result.get("metadata", {}).get("experiment"):
        response_data["metadata"] = {"experiment": experiment}
    return response_data


def map_flag_results_to_identity_response_data(
    flag_results: list[FlagResult[Any]],
    feature_types: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    return [
        map_flag_result_to_identity_response_data(flag_result, feature_types)
        for flag_result in flag_results
    ]


def _get_variant(flag_result: FlagResult[Any], feature_type: str) -> str | None:
    if feature_type != "MULTIVARIATE":
        return None
    variant = flag_result.get("variant")
    if variant is None and not flag_result["reason"].startswith("SPLIT; "):
        # An override without variants serves the control value.
        return CONTROL_VARIANT_KEY
    return variant


def convert_traits_to_dict(traits: list["TraitModel"]) -> dict[str, ContextValue]:
    return {trait.trait_key: trait.trait_value for trait in traits}


def map_traits_to_response_data(
    traits: list["TraitModel"],
) -> list[dict[str, Any]]:
    return [{"trait_key": t.trait_key, "trait_value": t.trait_value} for t in traits]
