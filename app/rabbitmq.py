import aio_pika
import json
import os
import asyncio
from typing import Optional

RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL",
    "amqp://admin:admin123@rabbitmq:5672/"
)

QUEUE_NAME = "task_queue"

_connection: Optional[aio_pika.Connection] = None
_channel: Optional[aio_pika.Channel] = None

async def get_rabbitmq_connection(max_retries: int = 30, retry_delay: int = 5):
    """
    Получение или создание соединения с RabbitMQ с повторными попытками
    """
    global _connection, _channel

    if _connection and not _connection.is_closed:
        return _channel

    for attempt in range(max_retries):
        try:
            print(f"Connecting to RabbitMQ... (attempt {attempt + 1}/{max_retries})")
            _connection = await aio_pika.connect_robust(RABBITMQ_URL)
            _channel = await _connection.channel()

            await _channel.declare_queue(
                QUEUE_NAME,
                durable=True
            )

            print("RabbitMQ connection established successfully")
            return _channel

        except Exception as e:
            if attempt < max_retries - 1:
                print(f"Failed to connect to RabbitMQ: {e}")
                print(f"Retrying in {retry_delay} seconds...")
                await asyncio.sleep(retry_delay)
            else:
                print(f"Failed to connect to RabbitMQ after {max_retries} attempts: {e}")
                raise

    return None

async def publish_task(task_id: str):
    """
    Публикация задачи в очередь
    """
    try:
        channel = await get_rabbitmq_connection()

        if not channel:
            raise Exception("RabbitMQ connection not available")

        message_body = json.dumps({"task_id": task_id})

        await channel.default_exchange.publish(
            aio_pika.Message(
                body=message_body.encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                content_type="application/json"
            ),
            routing_key=QUEUE_NAME
        )
        print(f"Task {task_id} published to RabbitMQ")

    except Exception as e:
        raise Exception(f"Failed to publish task to RabbitMQ: {str(e)}")

async def consume_tasks(callback):
    """
    Потребление задач из очереди
    """
    channel = await get_rabbitmq_connection()
    if not channel:
        raise Exception("RabbitMQ connection not available")

    queue = await channel.declare_queue(QUEUE_NAME, durable=True)

    print(f"Worker started consuming from queue: {QUEUE_NAME}")

    async with queue.iterator() as queue_iter:
        async for message in queue_iter:
            async with message.process():
                try:
                    body = json.loads(message.body.decode())
                    task_id = body["task_id"]
                    print(f"Received task: {task_id}")
                    await callback(task_id)
                except Exception as e:
                    print(f"Error processing message: {e}")
