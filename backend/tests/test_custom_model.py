from datetime import datetime

from app.work_queues.schemas import WorkQueueItemPublic


def test_custom_model_serialization_schema_keeps_field_types() -> None:
    schema = WorkQueueItemPublic.model_json_schema(mode="serialization")
    properties = schema["properties"]

    assert properties["id"]["type"] == "integer"
    assert properties["queue_id"]["type"] == "integer"
    assert properties["name"]["type"] == "string"
    assert properties["created_at"]["anyOf"][0]["format"] == "date-time"


def test_custom_model_serializes_datetime_in_legacy_format() -> None:
    item = WorkQueueItemPublic(
        id=1,
        queue_id=2,
        name="demo",
        created_at=datetime(2026, 5, 23, 10, 11, 12),
    )

    payload = item.model_dump(mode="json")

    assert payload["created_at"] == "2026-05-23T10:11:12+0000"
