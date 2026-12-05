
import json
import sqlite3
from kafka import KafkaConsumer
from kafka.structs import OffsetAndMetadata, TopicPartition
from detector import (
    THRESHOLD_PERCENT,
    calculate_change,
    is_anomaly,
    is_valid_price,
)

from storage import (
    initialize_database,
    save_anomaly_with_observation,
    save_price_observation,
)

def deserialize_message(message):
    """Deserialize a Kafka message, skipping malformed JSON."""
    try:
        return json.loads(message.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        print(f"Skipping malformed Kafka message: {error}")
        return None

def commit_message(consumer, message):
    """Commit the offset of a successfully processed Kafka message."""
    topic_partition = TopicPartition(message.topic, message.partition)

    offsets = {
        topic_partition: OffsetAndMetadata(message.offset + 1, "")
    }

    consumer.commit(offsets=offsets)

# Remember the most recent price for each cryptocurrency.
previous_prices = {}

# Ensure the database and its tables exist before processing messages.
initialize_database()

consumer = KafkaConsumer(
    "crypto-prices",
    bootstrap_servers="localhost:9092",
    auto_offset_reset="latest",
    group_id="crypto-anomaly-detector",
    value_deserializer=deserialize_message,
    enable_auto_commit=False,
)

print("Monitoring crypto prices... Press Ctrl+C to stop.")

try:
    for message in consumer:
        event = message.value

        if not isinstance(event, dict):
            print("Skipping malformed event:", event)
            commit_message(consumer, message)
            continue
        source = event.get("source", "unknown")
        prices = event.get("data", {})

        if not isinstance(prices, dict):
            print("Skipping malformed price data.")
            commit_message(consumer, message)
            continue

        for coin, currencies in prices.items():
            if not isinstance(currencies, dict):
                print(f"Skipping malformed price entry: {coin}")
                continue

            new_price = currencies.get("usd")

            if not is_valid_price(new_price):
                continue

            previous_price = previous_prices.get(coin)
            change_percent = None

            if previous_price is None:
                print(f"Baseline set: {coin} = ${new_price:,.2f}")
                save_price_observation(
                    coin, new_price, change_percent, source
                )
            else:
                change_percent = calculate_change(previous_price, new_price)

                if is_anomaly(change_percent):
                    print(
                        f"ANOMALY: {coin} changed by "
                        f"{change_percent:+.2f}% "
                        f"(${previous_price:,.2f} -> ${new_price:,.2f})"
                    )
                    save_anomaly_with_observation(
                        coin,
                        previous_price,
                        new_price,
                        change_percent,
                        THRESHOLD_PERCENT,
                        source,
                    )
                else:
                    print(
                        f"Normal: {coin} changed by "
                        f"{change_percent:+.2f}%"
                    )
                    save_price_observation(
                        coin, new_price, change_percent, source
                    )

            # Update the baseline for the next observation.
            previous_prices[coin] = new_price

        commit_message(consumer, message)
except KeyboardInterrupt:
    print("\nDetector stopped.")
except sqlite3.Error as error:
    print(f"Database error: {error}")
    print("Consumer stopped. The failed message was not committed.")
finally:
    consumer.close()
