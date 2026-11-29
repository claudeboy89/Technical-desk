from sqlalchemy.orm import Session

from app.models.runtime_config import RuntimeConfig


def get_runtime_config(db: Session) -> RuntimeConfig:
    config = db.query(RuntimeConfig).first()
    if config is None:
        config = RuntimeConfig()
        db.add(config)
        db.commit()
        db.refresh(config)
    return config
