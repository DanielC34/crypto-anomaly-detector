import runpy
import sys
import types
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import detector


def test_consumer_skips_invalid_price_and_processes_other_coins(monkeypatch):
    messages = [
    # Valid BTC baseline.
    SimpleNamespace(
        value={"source": "test", "data": {"BTC": {"usd": 100}}}
    ),

    # Unexpected event types.
    SimpleNamespace(value=None),
    SimpleNamespace(value=["unexpected", "list"]),

    # Invalid price data structure.
    SimpleNamespace(
        value={"source": "test", "data": "invalid"}
    ),

    # Invalid BTC entry, but valid ETH entry.
    SimpleNamespace(
        value={
            "source": "test",
            "data": {
                "BTC": "invalid",
                "ETH": {"usd": 50},
            },
        }
    ),

    # Invalid BTC price.
    SimpleNamespace(
        value={"source": "test", "data": {"BTC": {"usd": float("nan")}}}
    ),

    # Valid BTC price after all those bad messages.
    SimpleNamespace(
        value={"source": "test", "data": {"BTC": {"usd": 105}}}
    ),
    SimpleNamespace(
        value={"source": "test", "data": {"BTC": {"usd": 106}}}
    ),
]

    for offset, message in enumerate(messages):
        message.topic = "crypto-prices"
        message.partition = 0
        message.offset = offset


    observations = []
    anomalies = []
    calculated_changes = []
    consumer_instances = []

    class FakeKafkaConsumer:

        def __init__(self, *args, **kwargs):
            self.closed = False
            self.committed_offsets = []
            consumer_instances.append(self)

        def __iter__(self):
            return iter(messages)

        def commit(self, offsets):
            self.committed_offsets.append(offsets)

        def close(self):
            self.closed = True

    kafka_module = types.ModuleType("kafka")
    kafka_module.KafkaConsumer = FakeKafkaConsumer


    structs_module = types.ModuleType("kafka.structs")

    class FakeTopicPartition:
        def __init__(self, topic, partition):
            self.topic = topic
            self.partition = partition

    structs_module.TopicPartition = FakeTopicPartition
    structs_module.OffsetAndMetadata = lambda offset, metadata: (
        SimpleNamespace(offset=offset, metadata=metadata)
    )


    storage_module = types.ModuleType("storage")
    storage_module.initialize_database = lambda: None
    storage_module.save_anomaly_with_observation = (
        lambda *args: anomalies.append(args)
    )
    storage_module.save_price_observation = (
        lambda *args: observations.append(args)
    )

    def calculate_change(previous_price, new_price):
        calculated_changes.append((previous_price, new_price))
        return ((new_price - previous_price) / previous_price) * 100

    monkeypatch.setitem(sys.modules, "kafka", kafka_module)
    monkeypatch.setitem(sys.modules, "kafka.structs", structs_module)
    monkeypatch.setitem(sys.modules, "storage", storage_module)
    monkeypatch.setattr(detector, "calculate_change", calculate_change)
    monkeypatch.setattr(
        detector,
        "is_anomaly",
        lambda change_percent: change_percent == 5.0,
    )

    consumer_path = Path(__file__).with_name("consumer.py")
    runpy.run_path(str(consumer_path))

    assert calculated_changes == [(100, 105), (105, 106)]
    assert [(row[0], row[1]) for row in observations] == [
        ("BTC", 100),
        ("ETH", 50),
        ("BTC", 106),
    ]
    assert anomalies == [
        ("BTC", 100, 105, 5.0, detector.THRESHOLD_PERCENT, "test")
    ]
    assert len(consumer_instances) == 1
    assert len(consumer_instances[0].committed_offsets) == len(messages)

    committed_offsets = [
    next(iter(offsets.values())).offset
    for offsets in consumer_instances[0].committed_offsets
]

    assert committed_offsets == list(range(1, len(messages) + 1))
    assert consumer_instances[0].closed is True

def test_consumer_does_not_commit_message_when_database_fails(monkeypatch):
        message = SimpleNamespace(
        value={"source": "test", "data": {"BTC": {"usd": 100}}},
        topic="crypto-prices",
        partition=0,
        offset=0,
    )

        messages = [message]
        consumer_instances = []

        class FakeKafkaConsumer:
            def __init__(self, *args, **kwargs):
                self.closed = False
                self.committed_offsets = []
                consumer_instances.append(self)

            def __iter__(self):
                return iter(messages)

            def commit(self, offsets):
                self.committed_offsets.append(offsets)

            def close(self):
                self.closed = True

        kafka_module = types.ModuleType("kafka")
        kafka_module.KafkaConsumer = FakeKafkaConsumer

        structs_module = types.ModuleType("kafka.structs")

        class FakeTopicPartition:
            def __init__(self, topic, partition):
                self.topic = topic
                self.partition = partition

        structs_module.TopicPartition = FakeTopicPartition
        structs_module.OffsetAndMetadata = lambda offset, metadata: (
            SimpleNamespace(offset=offset, metadata=metadata)
        )

        storage_module = types.ModuleType("storage")
        storage_module.initialize_database = lambda: None

        def fail_database_save(*args):
            raise sqlite3.OperationalError("Simulated database failure")

        storage_module.save_price_observation = fail_database_save
        storage_module.save_anomaly_with_observation = fail_database_save

        monkeypatch.setitem(sys.modules, "kafka", kafka_module)
        monkeypatch.setitem(sys.modules, "kafka.structs", structs_module)
        monkeypatch.setitem(sys.modules, "storage", storage_module)

        consumer_path = Path(__file__).with_name("consumer.py")
        runpy.run_path(str(consumer_path))

        assert len(consumer_instances) == 1
        assert consumer_instances[0].committed_offsets == []
        assert consumer_instances[0].closed is True