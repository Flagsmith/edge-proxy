from typing import Any

import pytest

from edge_proxy.mappers import (
    map_flag_result_to_identity_response_data,
    map_flag_result_to_response_data,
    map_flag_results_to_response_data,
    map_traits_to_response_data,
)
from edge_proxy.models import TraitModel


@pytest.fixture()
def flag_result() -> dict[str, Any]:
    """Flag result from the new engine API."""
    return {
        "name": "feature_1",
        "enabled": False,
        "value": "feature_1_value",
        "reason": "DEFAULT",
        "metadata": {"id": 1},
    }


@pytest.fixture()
def multivariate_flag_result() -> dict[str, Any]:
    """Multivariate flag result from the new engine API."""
    return {
        "name": "multivariate_feature",
        "enabled": False,
        "value": None,
        "reason": "SPLIT; weight=50",
        "metadata": {"id": 4},
    }


@pytest.fixture()
def trait_data() -> dict[str, float]:
    return {"trait_key": "phIndex", "trait_value": 7.4}


@pytest.fixture()
def traits_data(
    trait_data: dict[str, float],
) -> list[dict[str, Any]]:
    return [
        trait_data,
        {"trait_key": "email", "trait_value": "notarealemail@fictitiousdomain.xyz"},
        {"trait_key": "userCategoryId", "trait_value": 12},
    ]


@pytest.fixture()
def trait_models() -> list[TraitModel]:
    return [
        TraitModel(trait_key="phIndex", trait_value=7.4),
        TraitModel(trait_key="email", trait_value="notarealemail@fictitiousdomain.xyz"),
        TraitModel(trait_key="userCategoryId", trait_value=12),
    ]


def test_map_flag_result_to_response_data__return_expected(
    multivariate_flag_result: dict[str, Any],
) -> None:
    # When
    result = map_flag_result_to_response_data(multivariate_flag_result)

    # Then
    assert result == {
        "enabled": False,
        "feature": {
            "id": 4,
            "name": "multivariate_feature",
            "type": "STANDARD",
        },
        "feature_state_value": None,
        "reason": "SPLIT; weight=50",
    }


def test_map_flag_result_to_response_data__with_feature_types__return_expected(
    multivariate_flag_result: dict[str, Any],
) -> None:
    # Given
    feature_types = {4: "MULTIVARIATE"}

    # When
    result = map_flag_result_to_response_data(multivariate_flag_result, feature_types)

    # Then
    assert result == {
        "enabled": False,
        "feature": {
            "id": 4,
            "name": "multivariate_feature",
            "type": "MULTIVARIATE",
        },
        "feature_state_value": None,
        "reason": "SPLIT; weight=50",
    }


def test_map_flag_results_to_response_data__return_expected(
    flag_result: dict[str, Any],
    multivariate_flag_result: dict[str, Any],
) -> None:
    # Given
    flag_results = [flag_result, multivariate_flag_result]

    # When
    result = map_flag_results_to_response_data(flag_results)

    # Then
    assert result == [
        {
            "enabled": False,
            "feature": {
                "id": 1,
                "name": "feature_1",
                "type": "STANDARD",
            },
            "feature_state_value": "feature_1_value",
            "reason": "DEFAULT",
        },
        {
            "enabled": False,
            "feature": {
                "id": 4,
                "name": "multivariate_feature",
                "type": "STANDARD",
            },
            "feature_state_value": None,
            "reason": "SPLIT; weight=50",
        },
    ]


def test_map_flag_results_to_response_data__with_feature_types__return_expected(
    flag_result: dict[str, Any],
    multivariate_flag_result: dict[str, Any],
) -> None:
    # Given
    flag_results = [flag_result, multivariate_flag_result]
    feature_types = {1: "STANDARD", 4: "MULTIVARIATE"}

    # When
    result = map_flag_results_to_response_data(flag_results, feature_types)

    # Then
    assert result == [
        {
            "enabled": False,
            "feature": {
                "id": 1,
                "name": "feature_1",
                "type": "STANDARD",
            },
            "feature_state_value": "feature_1_value",
            "reason": "DEFAULT",
        },
        {
            "enabled": False,
            "feature": {
                "id": 4,
                "name": "multivariate_feature",
                "type": "MULTIVARIATE",
            },
            "feature_state_value": None,
            "reason": "SPLIT; weight=50",
        },
    ]


@pytest.mark.parametrize(
    "feature_type, flag_result_update, expected_variant",
    [
        pytest.param(
            "STANDARD",
            {"reason": "DEFAULT", "variant": None},
            None,
            id="standard-feature",
        ),
        pytest.param(
            "MULTIVARIATE",
            {"reason": "SPLIT; weight=50", "variant": "variant-a"},
            "variant-a",
            id="split-into-keyed-variant",
        ),
        pytest.param(
            "MULTIVARIATE",
            {"reason": "SPLIT; weight=50", "variant": None},
            None,
            id="split-into-unkeyed-variant",
        ),
        pytest.param(
            "MULTIVARIATE",
            {"reason": "TARGETING_MATCH; segment=segment_1", "variant": None},
            "control",
            id="override-without-variants",
        ),
    ],
)
def test_map_flag_result_to_identity_response_data__feature_type__expected_variant(
    multivariate_flag_result: dict[str, Any],
    feature_type: str,
    flag_result_update: dict[str, Any],
    expected_variant: str | None,
) -> None:
    # Given
    flag_result = {**multivariate_flag_result, **flag_result_update}

    # When
    result = map_flag_result_to_identity_response_data(flag_result, {4: feature_type})

    # Then
    assert result["variant"] == expected_variant
    assert "metadata" not in result


def test_map_flag_result_to_identity_response_data__experiment__returns_metadata(
    multivariate_flag_result: dict[str, Any],
) -> None:
    # Given
    experiment = {"id": 1, "name": "checkout_experiment", "in_experiment": True}
    flag_result = {
        **multivariate_flag_result,
        "variant": "variant-a",
        "metadata": {"id": 4, "experiment": experiment},
    }

    # When
    result = map_flag_result_to_identity_response_data(flag_result, {4: "MULTIVARIATE"})

    # Then
    assert result == {
        "enabled": False,
        "feature": {
            "id": 4,
            "name": "multivariate_feature",
            "type": "MULTIVARIATE",
        },
        "feature_state_value": None,
        "reason": "SPLIT; weight=50",
        "variant": "variant-a",
        "metadata": {"experiment": experiment},
    }


def test_map_traits_to_response_data__return_expected(
    trait_models: list[TraitModel],
    traits_data: list[dict[str, Any]],
) -> None:
    # When
    result = map_traits_to_response_data(trait_models)

    # Then
    assert result == traits_data
