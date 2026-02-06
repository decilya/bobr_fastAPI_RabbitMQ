from sqlalchemy.orm import Session
from app import models

def create_task(db: Session, task_id: str, payload: str):
    """
    Создание новой задачи в базе данных
    """
    db_task = models.Task(
        id=task_id,
        payload=payload,
        status="pending"
    )

    db.add(db_task)
    db.commit()
    db.refresh(db_task)

    return db_task

def get_task(db: Session, task_id: str):
    """
    Получение задачи по ID
    """
    return db.query(models.Task).filter(models.Task.id == task_id).first()

def update_task_status(db: Session, task_id: str, status: str, result: str = None):
    """
    Обновление статуса задачи
    """
    db_task = get_task(db, task_id)
    if not db_task:
        return None

    db_task.status = status
    if result is not None:
        db_task.result = result

    db.commit()
    db.refresh(db_task)

    return db_task