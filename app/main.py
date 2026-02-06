from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
import uuid
from datetime import datetime
import os
import time
import sys

from app.database import get_db, engine, Base
from app.models import Task
from app.schemas import TaskCreate, TaskResponse
from app.rabbitmq import get_rabbitmq_connection, publish_task
from app.crud import create_task, get_task

@asynccontextmanager
async def lifespan(app: FastAPI):
    max_retries = 30
    retry_delay = 2

    print("Starting application...")

    for i in range(max_retries):
        try:
            # Создание таблиц при запуске
            Base.metadata.create_all(bind=engine)
            print("✓ Database tables created successfully")
            break
        except Exception as e:
            if i < max_retries - 1:
                print(f"Database not ready, retrying in {retry_delay} seconds... ({i+1}/{max_retries})")
                time.sleep(retry_delay)
            else:
                print(f"✗ Failed to connect to database after {max_retries} retries: {e}")
                raise

    for i in range(max_retries):
        try:
            await get_rabbitmq_connection()
            print("✓ RabbitMQ connection established successfully")
            break
        except Exception as e:
            if i < max_retries - 1:
                print(f"RabbitMQ not ready, retrying in {retry_delay} seconds... ({i+1}/{max_retries})")
                time.sleep(retry_delay)
            else:
                print(f"✗ Failed to connect to RabbitMQ after {max_retries} retries: {e}")
                # Не падаем, если RabbitMQ недоступен, чтобы API хоть запустился
                print("⚠ Warning: RabbitMQ connection failed, tasks will not be processed")

    print("✓ Application startup completed")
    print(f"✓ API available at: http://0.0.0.0:8000")
    print(f"✓ API docs available at: http://0.0.0.0:8000/docs")

    yield

    print("Shutting down application...")

app = FastAPI(
    title="Task Processing Service",
    description="Сервис для асинхронной обработки задач",
    version="1.0.0",
    lifespan=lifespan
)

@app.post("/tasks", response_model=TaskResponse, status_code=201)
async def create_new_task(
    task_data: TaskCreate,
    db: Session = Depends(get_db)
):
    """
    Создание новой задачи для обработки

    - **payload**: Произвольная строка для обработки
    """
    try:
        task_id = str(uuid.uuid4())
        task = create_task(
            db=db,
            task_id=task_id,
            payload=task_data.payload
        )

        print(f"✓ Task created: {task_id}")

        try:
            await publish_task(task_id)
            print(f"✓ Task published to queue: {task_id}")
        except Exception as e:
            # Если RabbitMQ недоступен, просто логируем ошибку
            print(f"⚠ Failed to publish task to RabbitMQ: {e}")
            # Обновляем статус на failed
            task.status = "failed"
            task.result = f"Failed to publish to queue: {e}"
            db.commit()

        return TaskResponse(
            id=task.id,
            payload=task.payload,
            status=task.status,
            result=task.result,
            created_at=task.created_at,
            updated_at=task.updated_at
        )

    except Exception as e:
        print(f"✗ Error creating task: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create task: {str(e)}"
        )

@app.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task_status(
    task_id: str,
    db: Session = Depends(get_db)
):
    """
    Получение статуса задачи по ID
    """
    task = get_task(db, task_id)

    if not task:
        raise HTTPException(
            status_code=404,
            detail=f"Task with id {task_id} not found"
        )

    return TaskResponse(
        id=task.id,
        payload=task.payload,
        status=task.status,
        result=task.result,
        created_at=task.created_at,
        updated_at=task.updated_at
    )

@app.get("/health")
async def health_check():
    """
    Проверка работоспособности сервиса
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "task-service",
        "version": "1.0.0"
    }

@app.get("/")
async def root():
    return {
        "message": "Task Processing Service",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "create_task": "POST /tasks",
            "get_task": "GET /tasks/{task_id}"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )