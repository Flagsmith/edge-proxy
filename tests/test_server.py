import copy
import typing

import pydantic_core
import pytest
from fastapi.testclient import TestClient
from pytest_mock import MockerFixture

from edge_proxy.main import serve
from edge_proxy.settings import EnvironmentKeyPair
from tests.fixtures.response_data import (
    environment_1,
    environment_with_experiment,
    environment_with_hide_disabled_flags,
    environment_with_multivariate_feature,
)

if typing.TYPE_CHECKING:
    from edge_proxy.environments import EnvironmentService


def test_get_flags(
    mocked_environment_cache,
    environment_1_feature_states_response_list: list[dict],
    client: TestClient,
) -> None:
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = environment_1
    response = client.get(
        "/api/v1/flags", headers={"X-Environment-Key": environment_key}
    )
    assert response.json() == environment_1_feature_states_response_list
    mocked_environment_cache.get_environment.assert_called_with(environment_key)


def test_get_flags_single_feature(
    mocked_environment_cache,
    environment_1_feature_states_response_list: list[dict],
    client: TestClient,
) -> None:
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = environment_1
    response = client.get(
        "/api/v1/flags",
        headers={"X-Environment-Key": environment_key},
        params={"feature": "feature_1"},
    )
    assert response.json() == environment_1_feature_states_response_list[0]
    mocked_environment_cache.get_environment.assert_called_with(environment_key)


def test_get_flags_single_feature__server_key_only_feature__return_expected(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = environment_1

    # When
    response = client.get(
        "/api/v1/flags",
        headers={"X-Environment-Key": environment_key},
        params={"feature": "feature_3"},
    )

    # Then
    assert response.status_code == 404
    assert response.json() == {
        "message": "feature 'feature_3' not found",
        "status": "not_found",
    }


def test_get_flags_unknown_key(
    mocked_environment_cache,
    client: TestClient,
):
    environment_key = "unknown_environment_key"
    mocked_environment_cache.get_environment.return_value = None
    response = client.get(
        "/api/v1/flags",
        headers={"X-Environment-Key": environment_key},
        params={"feature": "feature_1"},
    )
    assert response.status_code == 401
    assert response.json() == {
        "status": "unauthorized",
        "message": "unknown key 'unknown_environment_key'",
    }


def test_post_identity_with_traits(
    mocked_environment_cache,
    environment_1_feature_states_response_list_response_with_segment_override,
    client: TestClient,
):
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = environment_1
    data = {
        "traits": [{"trait_value": "test", "trait_key": "first_name"}],
        "identifier": "do_it_all_in_one_go_identity",
    }
    response = client.post(
        "/api/v1/identities/",
        headers={"X-Environment-Key": environment_key},
        content=pydantic_core.to_json(data),
    )
    assert response.json() == {
        "identifier": "do_it_all_in_one_go_identity",
        "flags": environment_1_feature_states_response_list_response_with_segment_override,
        "traits": data["traits"],
    }
    mocked_environment_cache.get_environment.assert_called_with(environment_key)


def test_post_identity__environment_with_overrides__expected_response(
    environment_service: "EnvironmentService",
    environment_1_feature_states_response_list_response_with_identity_override: list[
        dict[str, typing.Any]
    ],
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    identifier = "overridden-id"

    environment_service.cache.put_environment(environment_key, environment_1)

    data = {"identifier": identifier}

    # When
    response = client.post(
        "/api/v1/identities/",
        headers={"X-Environment-Key": environment_key},
        content=pydantic_core.to_json(data),
    )

    # Then
    assert response.json() == {
        "identifier": identifier,
        "flags": environment_1_feature_states_response_list_response_with_identity_override,
        "traits": [],
    }


def test_post_identity__invalid_trait_data__expected_response(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = environment_1
    data = {
        "traits": [{"trait_value": "a" * 2001, "trait_key": "first_name"}],
        "identifier": "do_it_all_in_one_go_identity",
    }

    # When
    response = client.post(
        "/api/v1/identities/",
        headers={"X-Environment-Key": environment_key},
        content=pydantic_core.to_json(data),
    )

    # Then
    assert response.status_code == 422
    assert response.json()["detail"][-1]["loc"] == [
        "body",
        "traits",
        0,
        "trait_value",
    ]
    assert response.json()["detail"][-1]["type"] == "string_too_long"


def test_get_identities(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    x_environment_key = "test_environment_key"
    identifier = "test_identifier"

    mocked_environment_cache.get_environment.return_value = environment_1

    response = client.get(
        "/api/v1/identities/",
        headers={"x-environment-key": x_environment_key},
        params={"identifier": identifier},
    )
    data = response.json()

    assert response.status_code == 200
    assert data["traits"] == []
    assert data["flags"]


def test_serve_passes_proxy_headers_setting(mocker: MockerFixture) -> None:
    # Given
    mock_settings = mocker.patch("edge_proxy.main.get_settings")
    mock_settings.return_value.server.proxy_headers = True

    mock_uvicorn = mocker.patch("edge_proxy.main.uvicorn.run")

    # When
    serve()

    # Then
    _, kwargs = mock_uvicorn.call_args
    assert kwargs.get("proxy_headers") is True


def test_get_environment_document(
    mocker: MockerFixture,
    client: TestClient,
) -> None:
    # Given
    environment_key_pairs = [
        EnvironmentKeyPair(server_side_key="ser.good", client_side_key="foo")
    ]
    mocker.patch(
        "edge_proxy.server.settings.environment_key_pairs", environment_key_pairs
    )
    mocker.patch(
        "edge_proxy.server.environment_service.cache"
    ).get_environment.return_value = environment_1

    # When
    response = client.get(
        "/api/v1/environment-document",
        headers={"X-Environment-Key": environment_key_pairs[0].server_side_key},
    )

    # Then
    assert response.status_code == 200
    assert response.json() == environment_1


def test_get_environment_document_missing_key(
    client: TestClient,
) -> None:
    # When
    response = client.get(
        "/api/v1/environment-document",
    )
    # Then
    assert response.status_code == 401


def test_get_environment_document_wrong_key(
    client: TestClient,
) -> None:
    # When
    response = client.get(
        "/api/v1/environment-document", headers={"X-Environment-Key": "ser.bad"}
    )
    # Then
    assert response.status_code == 401


def test_get_flags__client_key__hide_disabled_flags_enabled__only_returns_enabled_flags(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = (
        environment_with_hide_disabled_flags
    )

    # When
    response = client.get(
        "/api/v1/flags", headers={"X-Environment-Key": environment_key}
    )

    # Then
    assert response.status_code == 200
    flags = response.json()
    assert len(flags) == 1
    assert flags[0]["feature"]["name"] == "feature_2"
    assert flags[0]["enabled"] is True


def test_get_flags__client_key__hide_disabled_flags_disabled__returns_all_flags(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = environment_1

    # When
    response = client.get(
        "/api/v1/flags", headers={"X-Environment-Key": environment_key}
    )

    # Then
    assert response.status_code == 200
    flags = response.json()
    assert len(flags) == 2


def test_get_flags__server_key__hide_disabled_flags_enabled__returns_all_flags(
    mocker: MockerFixture,
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    server_key = "ser.test_server_key"
    client_key = "test_client_key"
    mocked_environment_cache.get_environment.return_value = (
        environment_with_hide_disabled_flags
    )
    mocker.patch(
        "edge_proxy.server.environment_service._get_client_key_from_server_key",
        return_value=client_key,
    )

    # When
    response = client.get("/api/v1/flags", headers={"X-Environment-Key": server_key})

    # Then
    assert response.status_code == 200
    flags = response.json()
    assert len(flags) == 3
    # Verify disabled flags are included (bypasses hide_disabled_flags for server keys)
    flag_names = {f["feature"]["name"] for f in flags}
    assert "feature_1" in flag_names  # disabled flag
    assert "feature_2" in flag_names  # enabled flag
    assert "feature_3" in flag_names  # disabled flag


def test_get_flags__client_key__hide_disabled_flags_enabled__single_disabled_feature__returns_404(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = (
        environment_with_hide_disabled_flags
    )

    # When
    response = client.get(
        "/api/v1/flags",
        headers={"X-Environment-Key": environment_key},
        params={"feature": "feature_1"},
    )

    # Then
    assert response.status_code == 404


def test_post_identity__client_key__hide_disabled_flags_enabled__only_returns_enabled_flags(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = (
        environment_with_hide_disabled_flags
    )
    data = {
        "identifier": "test_identifier",
        "traits": [],
    }

    # When
    response = client.post(
        "/api/v1/identities/",
        headers={"X-Environment-Key": environment_key},
        content=pydantic_core.to_json(data),
    )

    # Then
    assert response.status_code == 200
    response_data = response.json()
    flags = response_data["flags"]
    assert len(flags) == 1
    assert flags[0]["feature"]["name"] == "feature_2"
    assert flags[0]["enabled"] is True


def test_post_identity__client_key__hide_disabled_flags_disabled__returns_all_flags(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = environment_1
    data = {
        "identifier": "test_identifier",
        "traits": [],
    }

    # When
    response = client.post(
        "/api/v1/identities/",
        headers={"X-Environment-Key": environment_key},
        content=pydantic_core.to_json(data),
    )

    # Then
    assert response.status_code == 200
    response_data = response.json()
    flags = response_data["flags"]
    assert len(flags) == 2


def test_get_flags__multivariate_feature__returns_correct_type(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment_key = "test_environment_key"
    mocked_environment_cache.get_environment.return_value = (
        environment_with_multivariate_feature
    )

    # When
    response = client.get(
        "/api/v1/flags", headers={"X-Environment-Key": environment_key}
    )

    # Then
    assert response.status_code == 200
    flags = response.json()
    assert len(flags) == 2

    mv_flag = next(f for f in flags if f["feature"]["name"] == "mv_feature")
    assert mv_flag["feature"]["type"] == "MULTIVARIATE"
    assert mv_flag["feature"]["id"] == 4
    assert mv_flag["enabled"] is True

    standard_flag = next(f for f in flags if f["feature"]["name"] == "feature_1")
    assert standard_flag["feature"]["type"] == "STANDARD"


@pytest.mark.parametrize(
    "traits, expected_flag",
    [
        pytest.param(
            [{"trait_key": "plan", "trait_value": "beta"}],
            {
                "feature_state_value": "variant_value",
                "reason": "SPLIT; weight=100",
                "variant": "variant-a",
                "metadata": {
                    "experiment": {
                        "id": 1,
                        "name": "checkout_experiment",
                        "in_experiment": True,
                    }
                },
            },
            id="in-rollout-segment",
        ),
        pytest.param(
            [],
            {
                "feature_state_value": "control_value",
                "reason": "DEFAULT",
                "variant": "control",
                "metadata": {
                    "experiment": {
                        "id": 1,
                        "name": "checkout_experiment",
                        "in_experiment": False,
                    }
                },
            },
            id="outside-rollout-segment",
        ),
    ],
)
def test_post_identity__feature_in_experiment__returns_variant_and_experiment(
    mocked_environment_cache: typing.Any,
    client: TestClient,
    traits: list[dict[str, typing.Any]],
    expected_flag: dict[str, typing.Any],
) -> None:
    # Given
    mocked_environment_cache.get_environment.return_value = environment_with_experiment
    data = {"identifier": "user-1", "traits": traits}

    # When
    response = client.post(
        "/api/v1/identities/",
        headers={"X-Environment-Key": "test_environment_key"},
        content=pydantic_core.to_json(data),
    )

    # Then
    assert response.json()["flags"] == [
        {
            "feature": {"id": 5, "name": "checkout_cta", "type": "MULTIVARIATE"},
            "enabled": True,
            **expected_flag,
        }
    ]


def test_get_identities__feature_in_experiment__returns_variant_and_experiment(
    mocked_environment_cache: typing.Any,
    client: TestClient,
) -> None:
    # Given
    mocked_environment_cache.get_environment.return_value = environment_with_experiment

    # When
    response = client.get(
        "/api/v1/identities/",
        headers={"X-Environment-Key": "test_environment_key"},
        params={"identifier": "user-1"},
    )

    # Then
    assert response.json()["flags"] == [
        {
            "feature": {"id": 5, "name": "checkout_cta", "type": "MULTIVARIATE"},
            "enabled": True,
            "feature_state_value": "control_value",
            "reason": "DEFAULT",
            "variant": "control",
            "metadata": {
                "experiment": {
                    "id": 1,
                    "name": "checkout_experiment",
                    "in_experiment": False,
                }
            },
        }
    ]


def test_get_flags__feature_in_experiment__returns_no_variant_or_experiment(
    mocked_environment_cache: typing.Any,
    client: TestClient,
) -> None:
    # Given
    mocked_environment_cache.get_environment.return_value = environment_with_experiment

    # When
    response = client.get(
        "/api/v1/flags/", headers={"X-Environment-Key": "test_environment_key"}
    )

    # Then
    assert response.json() == [
        {
            "feature": {"id": 5, "name": "checkout_cta", "type": "MULTIVARIATE"},
            "enabled": True,
            "feature_state_value": "control_value",
            "reason": "STATIC",
        }
    ]


def test_get_flags__segment_needing_identity__returns_environment_default(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment = copy.deepcopy(environment_1)
    environment["project"]["segments"] = [
        {
            "id": 2,
            "name": "without_plan",
            "rules": [
                {
                    "type": "ALL",
                    "rules": [],
                    "conditions": [
                        {"operator": "IS_NOT_SET", "property_": "plan", "value": None}
                    ],
                }
            ],
            "feature_states": [
                {
                    "multivariate_feature_state_values": [],
                    "feature_state_value": "segment_override",
                    "featurestate_uuid": "e0b3c5a2-1f4d-4c6e-9a8b-7d2f3e4a5b6c",
                    "feature": {"name": "feature_2", "type": "STANDARD", "id": 2},
                    "enabled": True,
                }
            ],
        }
    ]
    mocked_environment_cache.get_environment.return_value = environment

    # When
    response = client.get(
        "/api/v1/flags",
        headers={"X-Environment-Key": "test_environment_key"},
        params={"feature": "feature_2"},
    )

    # Then
    assert response.status_code == 200
    assert response.json()["feature_state_value"] == "2.3"
    assert response.json()["reason"] == "STATIC"


@pytest.mark.parametrize(
    "prerequisite_enabled, expected_enabled, expected_value, expected_reason",
    [
        (
            True,
            True,
            "segment_override",
            "TARGETING_MATCH; segment=feature_2_on",
        ),
        (False, False, "feature_1_value", "DEFAULT"),
    ],
)
def test_get_flags__segment_depending_on_flag__serves_flag_by_prerequisite(
    mocked_environment_cache,
    client: TestClient,
    prerequisite_enabled: bool,
    expected_enabled: bool,
    expected_value: str,
    expected_reason: str,
) -> None:
    # Given
    environment = copy.deepcopy(environment_1)
    environment["feature_states"][1]["enabled"] = prerequisite_enabled
    environment["project"]["segments"] = [
        {
            "id": 2,
            "name": "feature_2_on",
            "rules": [
                {
                    "type": "ALL",
                    "rules": [],
                    "conditions": [
                        {
                            "operator": "EQUAL",
                            "property_": '$.flags["feature_2"].enabled',
                            "value": "true",
                        }
                    ],
                }
            ],
            "feature_states": [
                {
                    "multivariate_feature_state_values": [],
                    "feature_state_value": "segment_override",
                    "featurestate_uuid": "b7c1d2e3-4f5a-4b6c-8d7e-9f0a1b2c3d4e",
                    "feature": {"name": "feature_1", "type": "STANDARD", "id": 1},
                    "enabled": True,
                }
            ],
        }
    ]
    mocked_environment_cache.get_environment.return_value = environment

    # When
    response = client.get(
        "/api/v1/flags",
        headers={"X-Environment-Key": "test_environment_key"},
        params={"feature": "feature_1"},
    )

    # Then
    assert response.status_code == 200
    assert response.json()["enabled"] is expected_enabled
    assert response.json()["feature_state_value"] == expected_value
    assert response.json()["reason"] == expected_reason


def test_get_flags__segment_depending_on_environment__returns_segment_override(
    mocked_environment_cache,
    client: TestClient,
) -> None:
    # Given
    environment = copy.deepcopy(environment_1)
    environment["project"]["segments"] = [
        {
            "id": 2,
            "name": "environment_1_only",
            "rules": [
                {
                    "type": "ALL",
                    "rules": [],
                    "conditions": [
                        {
                            "operator": "EQUAL",
                            "property_": "$.environment.name",
                            "value": "environment_1",
                        }
                    ],
                }
            ],
            "feature_states": [
                {
                    "multivariate_feature_state_values": [],
                    "feature_state_value": "segment_override",
                    "featurestate_uuid": "c8d2e3f4-5a6b-4c7d-9e8f-0a1b2c3d4e5f",
                    "feature": {"name": "feature_2", "type": "STANDARD", "id": 2},
                    "enabled": True,
                }
            ],
        }
    ]
    mocked_environment_cache.get_environment.return_value = environment

    # When
    response = client.get(
        "/api/v1/flags",
        headers={"X-Environment-Key": "test_environment_key"},
        params={"feature": "feature_2"},
    )

    # Then
    assert response.status_code == 200
    assert response.json()["feature_state_value"] == "segment_override"
    assert response.json()["reason"] == "TARGETING_MATCH; segment=environment_1_only"


@pytest.mark.parametrize(
    "identifier, expected_value, expected_reason",
    [
        (
            "overridden-id",
            "segment_override",
            "TARGETING_MATCH; segment=feature_1_on",
        ),
        ("test_identity", "2.3", "DEFAULT"),
    ],
)
def test_post_identity__segment_depending_on_flag__serves_flag_by_identity_flag(
    environment_service: "EnvironmentService",
    client: TestClient,
    identifier: str,
    expected_value: str,
    expected_reason: str,
) -> None:
    # Given
    environment_key = "test_environment_key"
    environment = copy.deepcopy(environment_1)
    environment["project"]["segments"] = [
        {
            "id": 2,
            "name": "feature_1_on",
            "rules": [
                {
                    "type": "ALL",
                    "rules": [],
                    "conditions": [
                        {
                            "operator": "EQUAL",
                            "property_": "$.flags.feature_1.enabled",
                            "value": "true",
                        }
                    ],
                }
            ],
            "feature_states": [
                {
                    "multivariate_feature_state_values": [],
                    "feature_state_value": "segment_override",
                    "featurestate_uuid": "d9e3f4a5-6b7c-4d8e-8f9a-1b2c3d4e5f6a",
                    "feature": {"name": "feature_2", "type": "STANDARD", "id": 2},
                    "enabled": True,
                }
            ],
        }
    ]
    environment_service.cache.put_environment(environment_key, environment)

    # When
    response = client.post(
        "/api/v1/identities/",
        headers={"X-Environment-Key": environment_key},
        content=pydantic_core.to_json({"identifier": identifier}),
    )

    # Then
    assert response.status_code == 200
    feature_2 = next(
        flag
        for flag in response.json()["flags"]
        if flag["feature"]["name"] == "feature_2"
    )
    assert feature_2["feature_state_value"] == expected_value
    assert feature_2["reason"] == expected_reason
