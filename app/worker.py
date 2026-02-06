import asyncio
import random
import sys
import os
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.rabbitmq import consume_tasks
from app.crud import update_task_status

async def process_task(task_id: str):
    """
    Обработка задачи: имитация длительной операции
    """
    print(f"Processing task: {task_id}")

    db: Session = SessionLocal()
    try:
        update_task_status(db, task_id, "processing")

        process_time = random.uniform(2, 5)
        await asyncio.sleep(process_time)

        if random.random() < 0.1:
            raise Exception("Random processing error")

        result = f"Processed in {process_time:.2f} seconds"
        update_task_status(db, task_id, "done", result)
        print(f"Task {task_id} completed successfully")

    except Exception as e:
        error_result = f"Error: {str(e)}"
        update_task_status(db, task_id, "failed", error_result)
        print(f"Task {task_id} failed: {e}")

    finally:
        db.close()

async def main():
    """
    Основная функция воркера
    """
    max_retries = 30
    retry_delay = 5

    for i in range(max_retries):
        try:
            print(f"Worker started. Waiting for tasks... (attempt {i+1}/{max_retries})")

            await consume_tasks(process_task)
            break

        except Exception as e:
            if i < max_retries - 1:
                print(f"Failed to connect to RabbitMQ: {e}")
                print(f"Retrying in {retry_delay} seconds...")
                await asyncio.sleep(retry_delay)
            else:
                print(f"Failed to connect to RabbitMQ after {max_retries} attempts: {e}")
                raise

if __name__ == "__main__":
    asyncio.run(main())