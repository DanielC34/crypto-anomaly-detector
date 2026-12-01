
from detector import calculate_change, is_anomaly, is_valid_price
import pytest



def test_calculate_percentage_decrease():
    result = calculate_change(100_000, 97_000)

    assert result == -3.0

def test_calculate_percentage_increase():
    result = calculate_change(100_000, 103_000)

    assert result == 3.0

def test_calculate_no_price_change():
    result = calculate_change(100_000, 100_000)

    assert result == 0.0

def test_detects_price_increase_above_threshold():
    assert is_anomaly(3.0) is True

def test_detects_price_decrease_above_threshold():
    assert is_anomaly(-3.0) is True

def test_exact_negative_threshold_is_not_anomaly():
    assert is_anomaly(-2.0) is False

def test_exact_positive_threshold_is_not_anomaly():
    assert is_anomaly(2.0) is False

def test_small_price_increase_is_not_anomaly():
    assert is_anomaly(1.5) is False

def test_small_price_decrease_is_not_anomaly():
    assert is_anomaly(-1.5) is False

def test_zero_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(0, 100)

def test_negative_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(-100, 100)

def test_zero_new_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(100, 0)

def test_negative_new_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(100, -50)

def test_boolean_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(True, 100)

def test_boolean_new_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(100, True)

def test_string_new_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(100, "not-a-price")

def test_none_new_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(100, None)

def test_none_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(None, 100)

def test_custom_threshold_is_respected():
    assert is_anomaly(4.0, threshold=5.0) is False

def test_custom_threshold_detects_anomaly():
    assert is_anomaly(6.0, threshold=5.0) is True

def test_nan_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(float("nan"), 100)

def test_infinite_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(float("inf"), 100)

def test_infinite_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(float("inf"), 100)

def test_negative_infinite_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(float("-inf"), 100)

def test_infinite_new_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(100, float("inf"))

def test_infinite_previous_price_raises_error():
    with pytest.raises(ValueError):
        calculate_change(float("inf"), 100)

@pytest.mark.parametrize("price", [100, 99.5, 0.01])
def test_valid_price_returns_true(price):
    assert is_valid_price(price) is True


@pytest.mark.parametrize(
    "price",
    [
        0,
        -10,
        True,
        False,
        "100",
        None,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_price_returns_false(price):
    assert is_valid_price(price) is False