
import json
import time

import requests
from kafka import KafkaProducer
from kafka.errors import KafkaError

def publish_event(producer, event):
    """Publish an event and report whether delivery succeeded."""
    try:
        future = producer.send("crypto-prices", value=event)
        future.get(timeout=10)

        print("Sent:", event)
        return True

    except KafkaError as error:
        print("Kafka publishing failed:", error)
        return False

def main():
    producer = None

    url = "https://api.coingecko.com/api/v3/simple/price"

    params = {
        "ids": "bitcoin,ethereum,solana",
        "vs_currencies": "usd"
    }

    try:
        # Connect to Kafka once and keep the connection open.
        producer = KafkaProducer(
            bootstrap_servers="localhost:9092",
            value_serializer=lambda v: json.dumps(v).encode("utf-8")
        )

        while True:
            try:
                # Fetch the latest crypto prices.
                response = requests.get(url, params=params, timeout=15)
                response.raise_for_status()
                data = response.json()

                # Package the prices into an event.
                event = {
                    "source": "coingecko",
                    "data": data
                }

                # Send the event and wait for its delivery result.
                publish_event(producer, event)

            except requests.RequestException as error:
                print("Price fetch failed:", error)

            except KafkaError as error:
                print("Kafka publishing failed:", error)

            # Wait 60 seconds before the next fetch.
            time.sleep(60)

    except KeyboardInterrupt:
        print("Producer stopped.")

    except KafkaError as error:
        print("Kafka connection failed:", error)
        raise

    finally:
        if producer is not None:
            producer.close()


if __name__ == "__main__":
    main()
