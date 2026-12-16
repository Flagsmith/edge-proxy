import copy
import tomllib
import unittest.mock
from datetime import datetime
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import httpx
import pytest
from freezegun import freeze_time
import pydantic_core
from pytest_mock import MockerFixture
from structlog.testing import capture_logs

from edge_proxy.environments import USER_AGENT, EnvironmentService, _get_user_agent
from edge_proxy.exceptions import (
    FeatureNotFoundError,
    FlagsmithUnknownKeyError,
)
from edge_proxy.models import IdentityWithTraits
from edge_proxy.settings import (
    AppSettings,
    EndpointCacheSettings,
    EndpointCachesSettings,
)
from tests.fixtures.response_data import environment_1, environment_1_api_key

pytestmark = pytest.mark.asyncio

client_key_2 = "test_env_key_2"

settings = AppSettings(
    api_url="http://127.0.0.1:8000/api/v1",
    environment_key_pairs=[
        {"server_side_key": "ser.key1", "client_side_key": environment_1_api_key},
        {"server_side_key": "ser.key2", "client_side_key": client_key_2},
    ],
)
now = datetime.now()


async def test_refresh_makes_correct_http_call(mocker: MockerFixture):
    # Given
    mock_client = mocker.AsyncMock()
    mock_client.get.side_effect = [
        unittest.mock.Mock(text='{"key1": "value1"}'),
        unittest.mock.Mock(text='{"key2": "value2"}'),
    ]

    environment_service = EnvironmentService(client=mock_client, settings=settings)

    # When
    with freeze_time(now):
        await environment_service.refresh_environment_caches()

    # Then
    mock_client.get.assert_has_calls(
        [
            mocker.call(
                url=f"{settings.api_url}/environment-document/",
                headers={
                    "User-Agent": USER_AGENT,
                    "X-Environment-Key": settings.environment_key_pairs[
                        0
                    ].server_side_key,
                },
            ),
            mocker.call(
                url=f"{settings.api_url}/environment-document/",
                headers={
                    "User-Agent": USER_AGENT,
                    "X-Environment-Key": settings.environment_key_pairs[
                        1
                    ].server_side_key,
                },
            ),
        ]
    )
    assert environment_service.last_updated_at == now


async def test_refresh_does_not_update_last_updated_at_if_any_request_fails(
    mocker: MockerFixture,
):
    # Given
    mock_client = mocker.AsyncMock()
    mock_client.get.side_effect = [
        httpx.ConnectTimeout("timeout"),
        unittest.mock.Mock(text='{"key2": "value2"}'),
    ]
    environment_service = EnvironmentService(client=mock_client, settings=settings)

    # When
    await environment_service.refresh_environment_caches()

    # Then
    assert environment_service.last_updated_at is None


async def test_get_environment_works_correctly(mocker: MockerFixture):
    # Given
    mock_client = mocker.AsyncMock()
    doc_1 = {"key1": "value1"}
    doc_2 = {"key2": "value2"}

    mock_client.get.side_effect = [
        mocker.MagicMock(
            text=pydantic_core.to_json(doc_1), raise_for_status=lambda: None
        ),
        mocker.MagicMock(
            text=pydantic_core.to_json(doc_2), raise_for_status=lambda: None
        ),
    ]

    environment_service = EnvironmentService(settings=settings, client=mock_client)

    # When
    await environment_service.refresh_environment_caches()

    # Next, test that get environment return correct document
    assert (
        environment_service.get_environment(
            environment_key=settings.environment_key_pairs[0].client_side_key
        )
        == doc_1
    )
    assert (
        environment_service.get_environment(
            environment_key=settings.environment_key_pairs[1].client_side_key
        )
        == doc_2
    )
    assert mock_client.get.call_count == 2

    # Next, let's verify that any additional call to get_environment does not call fetch document
    environment_service.get_environment(
        environment_key=settings.environment_key_pairs[0].client_side_key
    )
    environment_service.get_environment(
        environment_key=settings.environment_key_pairs[1].client_side_key
    )
    assert mock_client.get.call_count == 2


def test_get_environment_raises_for_unknown_keys():
    environment_service = EnvironmentService(settings=settings)
    with pytest.raises(FlagsmithUnknownKeyError):
        environment_service.get_environment(environment_key="test_env_key_unknown")


async def test_refresh_environment_caches_clears_endpoint_caches_if_environment_changes(
    mocker: MockerFixture,
) -> None:
    # Given
    # we create a new settings object which includes caching settings
    _settings = AppSettings(
        environment_key_pairs=[
            {"client_side_key": environment_1_api_key, "server_side_key": "ser.key"}
        ],
        endpoint_caches=EndpointCachesSettings(
            flags=EndpointCacheSettings(use_cache=True),
            identities=EndpointCacheSettings(use_cache=True),
        ),
    )

    # let's create a modified environment document
    modified_document = copy.deepcopy(environment_1)
    modified_document["feature_states"].pop()

    # and set up the client to return the initial document twice and
    # subsequently the modified one
    mocked_client = mocker.AsyncMock()
    mocked_client.get.side_effect = [
        mocker.MagicMock(
            text=pydantic_core.to_json(environment_1), raise_for_status=lambda: None
        ),
        mocker.MagicMock(
            text=pydantic_core.to_json(environment_1), raise_for_status=lambda: None
        ),
        mocker.MagicMock(
            text=pydantic_core.to_json(modified_document), raise_for_status=lambda: None
        ),
    ]

    # Now let's create the environment service, refresh the environment caches and
    # make a call to get_flags_response_data method. This will initialise the LRU
    # cache on the get_flags_response_data method.
    environment_service = EnvironmentService(settings=_settings, client=mocked_client)
    await environment_service.refresh_environment_caches()
    environment_service.get_flags_response_data(environment_1_api_key)
    assert environment_service.get_flags_response_data.cache_info().currsize == 1

    # Refreshing the environment caches a second time shouldn't clear the cache
    # since the environment document is the same as what's in the environment cache.
    await environment_service.refresh_environment_caches()
    assert environment_service.get_flags_response_data.cache_info().currsize == 1

    # When
    # We refresh the environment caches again (which should return a modified environment)
    await environment_service.refresh_environment_caches()

    # Then
    # The LRU cache on the get_flags_response_data method has been reset.
    assert environment_service.get_flags_response_data.cache_info().currsize == 0


async def test_refresh_environment_caches_sets_last_modified_if_environment_was_cached(
    mocker: MockerFixture,
):
    # Given
    # An EnvironmentService that saves the last If-Modified-Since request header its client used
    if_modified_since = ""

    def save_if_modified_since(**kwargs):
        nonlocal if_modified_since
        if headers := kwargs.get("headers"):
            if_modified_since = headers.get("If-Modified-Since")
        return mocker.MagicMock(
            text=pydantic_core.to_json(environment_1),
        )

    mocked_client = mocker.AsyncMock()
    mocked_client.get.side_effect = save_if_modified_since
    environment_service = EnvironmentService(settings=settings, client=mocked_client)

    # When
    # We refresh its environment caches
    await environment_service.refresh_environment_caches()
    # Then
    # No If-Modified-Since request header is sent initially
    assert not if_modified_since

    # When
    # We refresh the caches while having an existing valid cache
    await environment_service.refresh_environment_caches()
    # Then
    # If-Modified-Since is set to the environment's updated_at in HTTP date format
    assert if_modified_since == "Sun, 20 Jul 1969 20:17:40 GMT"


async def test_refresh_environment_caches__deleted_identity_override__cached_expected(
    mocker: MockerFixture,
) -> None:
    # Given
    modified_document = copy.deepcopy(environment_1)
    modified_document["identity_overrides"] = []

    mocked_client = mocker.AsyncMock()
    mocked_client.get.side_effect = [
        mocker.MagicMock(
            text=pydantic_core.to_json(environment_1), raise_for_status=lambda: None
        ),
        mocker.MagicMock(
            text=pydantic_core.to_json(modified_document), raise_for_status=lambda: None
        ),
    ]

    environment_service = EnvironmentService(
        settings=AppSettings(
            api_url="http://127.0.0.1:8000/api/v1",
            environment_key_pairs=[
                {
                    "server_side_key": "ser.key1",
                    "client_side_key": environment_1_api_key,
                },
            ],
        ),
        client=mocked_client,
    )

    # When
    await environment_service.refresh_environment_caches()

    # Then
    assert environment_service.get_identity_response_data(
        IdentityWithTraits(identifier="overridden-id"),
        environment_1_api_key,
    ) == {
        "identifier": "overridden-id",
        "flags": [
            {
                "enabled": True,
                "feature": {
                    "id": 1,
                    "name": "feature_1",
                    "type": "STANDARD",
                },
                "feature_state_value": "identity_override",
                "reason": "TARGETING_MATCH; segment=identity_overrides",
                "variant": None,
            },
            {
                "enabled": True,
                "feature": {
                    "id": 2,
                    "name": "feature_2",
                    "type": "STANDARD",
                },
                "feature_state_value": "2.3",
                "reason": "DEFAULT",
                "variant": None,
            },
        ],
        "traits": [],
    }

    # When
    # We refresh the environment caches again
    # and receive a document with the identity override removed
    await environment_service.refresh_environment_caches()

    # Then
    assert environment_service.get_identity_response_data(
        IdentityWithTraits(identifier="overridden-id"), environment_1_api_key
    ) == {
        "identifier": "overridden-id",
        "flags": [
            {
                "enabled": False,
                "feature": {"id": 1, "name": "feature_1", "type": "STANDARD"},
                "feature_state_value": "feature_1_value",
                "reason": "STATIC",
                "variant": None,
            },
            {
                "enabled": True,
                "feature": {"id": 2, "name": "feature_2", "type": "STANDARD"},
                "feature_state_value": "2.3",
                "reason": "DEFAULT",
                "variant": None,
            },
        ],
        "traits": [],
    }


async def test_get_identity_flags_response_skips_cache_for_different_identity(
    mocker: MockerFixture,
) -> None:
    # Given
    # we create a new settings object which includes caching settings
    _settings = AppSettings(
        environment_key_pairs=[
            {"client_side_key": environment_1_api_key, "server_side_key": "ser.key"}
        ],
        endpoint_caches=EndpointCachesSettings(
            identities=EndpointCacheSettings(use_cache=True),
        ),
    )

    mocked_client = mocker.AsyncMock()
    mocked_client.get.return_value = mocker.MagicMock(
        text=pydantic_core.to_json(environment_1), raise_for_status=lambda: None
    )

    environment_service = EnvironmentService(settings=_settings, client=mocked_client)
    await environment_service.refresh_environment_caches()

    # When
    # We retrieve the flags for 2 separate identities
    environment_service.get_identity_response_data(
        IdentityWithTraits(identifier="foo"), environment_1_api_key
    )
    environment_service.get_identity_response_data(
        IdentityWithTraits(identifier="bar"), environment_1_api_key
    )

    # Then
    # we get 2 cache misses
    assert environment_service.get_identity_response_data.cache_info().currsize == 2
    assert environment_service.get_identity_response_data.cache_info().misses == 2
    assert environment_service.get_identity_response_data.cache_info().hits == 0


async def test_get_flags_response_data_skips_filter_for_server_key(
    mocker: MockerFixture,
) -> None:
    # Given
    # We create a new settings object that contains a server key as a client_side_key
    api_key = "ser." + environment_1_api_key
    _settings = AppSettings(
        environment_key_pairs=[{"client_side_key": api_key, "server_side_key": api_key}]
    )

    mocked_client = mocker.AsyncMock()
    mocked_client.get.return_value = mocker.MagicMock(
        text=pydantic_core.to_json(environment_1), raise_for_status=lambda: None
    )

    environment_service = EnvironmentService(settings=_settings, client=mocked_client)
    await environment_service.refresh_environment_caches()

    # When
    # We retrieve the flag response data
    flags = environment_service.get_flags_response_data(api_key)
    specific_flag = environment_service.get_flags_response_data(api_key, "feature_3")

    # Then
    # we get the server-side only flag
    assert len(flags) == 3
    assert flags[2].get("feature").get("name") == "feature_3"
    assert specific_flag.get("feature").get("name") == "feature_3"


async def test_get_flags_response_data_filters_server_side_features_for_client_key(
    mocker: MockerFixture,
) -> None:
    # Given
    # We create a new settings object that contains a client side key
    _settings = AppSettings(
        environment_key_pairs=[
            {"client_side_key": environment_1_api_key, "server_side_key": "ser.key"}
        ]
    )

    mocked_client = mocker.AsyncMock()
    mocked_client.get.return_value = mocker.MagicMock(
        text=pydantic_core.to_json(environment_1), raise_for_status=lambda: None
    )

    environment_service = EnvironmentService(settings=_settings, client=mocked_client)
    await environment_service.refresh_environment_caches()

    # When
    # We retrieve the flag response data
    flags = environment_service.get_flags_response_data(environment_1_api_key)
    with pytest.raises(FeatureNotFoundError):
        environment_service.get_flags_response_data(environment_1_api_key, "feature_3")

    # Then
    # we only get the two client side flags
    assert len(flags) == 2


async def test_get_identity_flags_response_skips_filter_for_server_key(
    mocker: MockerFixture,
) -> None:
    # Given
    # We create a new settings object that contains a server key as a client_side_key
    api_key = "ser." + environment_1_api_key
    _settings = AppSettings(
        environment_key_pairs=[{"client_side_key": api_key, "server_side_key": api_key}]
    )

    mocked_client = mocker.AsyncMock()
    mocked_client.get.return_value = mocker.MagicMock(
        text=pydantic_core.to_json(environment_1), raise_for_status=lambda: None
    )

    environment_service = EnvironmentService(settings=_settings, client=mocked_client)
    await environment_service.refresh_environment_caches()

    # When
    # We retrieve the flags for an identity
    result = environment_service.get_identity_response_data(
        IdentityWithTraits(identifier="foo"), api_key
    )

    # Then
    # we get the server-side only flag
    flags = result.get("flags")
    assert len(flags) == 3
    assert flags[2].get("feature").get("name") == "feature_3"


async def test_user_agent__returns_edge_proxy_name_and_version() -> None:
    # Given
    pyproject = tomllib.loads(
        (Path(__file__).parent.parent / "pyproject.toml").read_text()
    )

    # When
    user_agent = _get_user_agent()

    # Then
    assert (
        user_agent == f"flagsmith-edge-proxy-python/{pyproject['project']['version']}"
    )
    assert user_agent == USER_AGENT


async def test_user_agent__version_not_found__returns_unknown(
    mocker: MockerFixture,
) -> None:
    # Given
    mocker.patch("edge_proxy.environments.version", side_effect=PackageNotFoundError)

    # When
    user_agent = _get_user_agent()

    # Then
    assert user_agent == "flagsmith-edge-proxy-python/unknown"


async def test_refresh_environment_caches__sends_user_agent_header() -> None:
    # Given
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"api_key": "value"})

    environment_service = EnvironmentService(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        settings=settings,
    )

    # When
    await environment_service.refresh_environment_caches()

    # Then
    assert len(requests) == len(settings.environment_key_pairs)
    assert all(request.headers["User-Agent"] == USER_AGENT for request in requests)


@pytest.mark.parametrize("non_finite", ["NaN", "Infinity", "-Infinity"])
async def test_refresh_environment_caches__non_finite_number__rejects_document(
    mocker: MockerFixture,
    non_finite: str,
) -> None:
    # Given
    mock_client = mocker.AsyncMock()
    mock_client.get.side_effect = [
        unittest.mock.Mock(text=f'{{"key1": {non_finite}}}'),
        unittest.mock.Mock(text='{"key2": "value2"}'),
    ]
    environment_service = EnvironmentService(client=mock_client, settings=settings)

    # When
    await environment_service.refresh_environment_caches()

    # Then
    assert environment_service.cache.get_environment(environment_1_api_key) is None
    assert environment_service.last_updated_at is None


async def test_refresh_environment_caches__invalid_json__logs_error_and_skips_document(
    mocker: MockerFixture,
) -> None:
    # Given
    mock_client = mocker.AsyncMock()
    mock_client.get.side_effect = [
        unittest.mock.Mock(text='{"key1": '),
        unittest.mock.Mock(text='{"key2": "value2"}'),
    ]
    environment_service = EnvironmentService(client=mock_client, settings=settings)

    # When
    with capture_logs() as logs:
        await environment_service.refresh_environment_caches()

    # Then
    assert environment_service.cache.get_environment(environment_1_api_key) is None
    assert environment_service.last_updated_at is None
    assert logs == [
        {
            "client_side_key": environment_1_api_key,
            "event": "error_fetching_document",
            "exc_info": True,
            "log_level": "error",
        },
    ]


async def test_refresh_environment_caches__value_error_after_fetch__propagates(
    mocker: MockerFixture,
) -> None:
    # Given
    mock_client = mocker.AsyncMock()
    mock_client.get.return_value = unittest.mock.Mock(text='{"key1": "value1"}')
    environment_service = EnvironmentService(client=mock_client, settings=settings)
    mocker.patch.object(
        environment_service.cache,
        "put_environment",
        side_effect=ValueError("unrelated"),
    )

    # When / Then
    with pytest.raises(ValueError, match="unrelated"):
        await environment_service.refresh_environment_caches()
