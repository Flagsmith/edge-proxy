import pytest

from edge_proxy.responses import FastJSONResponse


@pytest.mark.parametrize("non_finite", [float("nan"), float("inf"), float("-inf")])
def test_fast_json_response__non_finite_float__renders_null(
    non_finite: float,
) -> None:
    # Given / When
    response = FastJSONResponse({"value": non_finite})

    # Then
    assert response.body == b'{"value":null}'
