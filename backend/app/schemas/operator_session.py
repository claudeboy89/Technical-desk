import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OperatorSessionCreate(BaseModel):
    """Generic credential bag — different operators need different
    fields (username/password, an API key, a session cookie...); this
    layer never validates or interprets them, only encrypts and stores
    them (section 12).
    """

    credentials: dict[str, str]
    expires_at: datetime | None = None


class OperatorSessionRead(BaseModel):
    """Never includes the credential itself — only metadata about it.
    Storing a session returns this, not the secret you just sent.
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    operator_id: uuid.UUID
    user_id: uuid.UUID
    is_valid: bool
    expires_at: datetime | None
    last_validated_at: datetime | None
    created_at: datetime
    updated_at: datetime
