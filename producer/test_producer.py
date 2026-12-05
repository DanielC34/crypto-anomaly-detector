
from unittest.mock import Mock

from kafka.errors import KafkaTimeoutError

from producer import publish_event


def test_publish_event_successfully():
    producer = Mock()
    future = Mock()
    producer.send.return_value = future

    event = {
        "source": "coingecko",
        "data": {"bitcoin": {"usd": 92000}}
    }

    result = publish_event(producer, event)

    assert result is True
    producer.send.assert_called_once_with(
        "crypto-prices",
        value=event
    )
    future.get.assert_called_once_with(timeout=10)


def test_publish_event_handles_delivery_failure():
    producer = Mock()
    future = Mock()
    future.get.side_effect = KafkaTimeoutError("Delivery timed out")
    producer.send.return_value = future

    event = {
        "source": "coingecko",
        "data": {"bitcoin": {"usd": 92000}}
    }

    result = publish_event(producer, event)

    assert result is False

def test_publish_event_handles_send_failure():
    producer = Mock()
    producer.send.side_effect = KafkaTimeoutError("Broker unavailable")

    event = {
        "source": "coingecko",
        "data": {"bitcoin": {"usd": 92000}}
    }

    result = publish_event(producer, event)

    assert result is False
    producer.send.assert_called_once()

    producer.send.assert_called_once_with(
    "crypto-prices",
    value=event
)