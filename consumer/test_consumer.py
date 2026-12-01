import runpy
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import detector


def test_consumer_skips_invalid_price_and_processes_other_coins(monkeypatch):
    messages = [
        SimpleNamespace(
            value={"source": "test", "data": {"BTC": {"usd": 100}}}
        ),
        SimpleNamespace(
            value={
                "source": "test",
                "data": {
                    "BTC": {"usd": float("nan")},
                    "ETH": {"usd": 50},
                },
            }
        ),
        SimpleNamespace(
            value={"source": "test", "data": {"BTC": {"usd": 105}}}
        ),
    ]
    observations = []
    calculated_changes = []
    consumer_instances = []

    class FakeKafkaConsumer:
        def __init__(self, *args, **kwargs):
            self.closed = False
            consumer_instances.append(self)

        def __iter__(self):
            return iter(messages)

        def close(self):
            self.closed = True

    kafka_module = types.ModuleType("kafka")
    kafka_module.KafkaConsumer = FakeKafkaConsumer
    storage_module = types.ModuleType("storage")
    storage_module.initialize_database = lambda: None
    storage_module.save_anomaly = lambda *args: None
    storage_module.save_price_observation = (
        lambda *args: observations.append(args)
    )

    def calculate_change(previous_price, new_price):
        calculated_changes.append((previous_price, new_price))
        return ((new_price - previous_price) / previous_price) * 100

    monkeypatch.setitem(sys.modules, "kafka", kafka_module)
    monkeypatch.setitem(sys.modules, "storage", storage_module)
    monkeypatch.setattr(detector, "calculate_change", calculate_change)
    monkeypatch.setattr(detector, "is_anomaly", lambda change_percent: False)

    consumer_path = Path(__file__).with_name("consumer.py")
    runpy.run_path(str(consumer_path))

    assert calculated_changes == [(100, 105)]
    assert [(row[0], row[1]) for row in observations] == [
        ("BTC", 100),
        ("ETH", 50),
        ("BTC", 105),
    ]
    assert len(consumer_instances) == 1
    assert consumer_instances[0].closed is True
