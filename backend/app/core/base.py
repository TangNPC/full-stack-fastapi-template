from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, model_serializer


def _serialize_datetime(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo("UTC"))
    return value.strftime("%Y-%m-%dT%H:%M:%S%z")


def _serialize_json_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return _serialize_datetime(value)
    if isinstance(value, dict):
        return {key: _serialize_json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_serialize_json_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_serialize_json_value(item) for item in value)
    return value


class CustomModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    @model_serializer(mode="wrap", when_used="json")
    def _serialize_model_for_json(self, handler):
        data = handler(self)
        for key, value in self.__dict__.items():
            data[key] = _serialize_json_value(value)
        return data

    def serializable_dict(self, **kwargs):
        return self.model_dump(mode="json", **kwargs)
