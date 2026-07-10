from datetime import datetime

from app.login_records.schemas import LoginRecordPublic


def test_custom_model_serialization_schema_keeps_field_types() -> None:
    schema = LoginRecordPublic.model_json_schema(mode="serialization")
    properties = schema["properties"]

    assert properties["id"]["type"] == "integer"
    assert properties["user_id"]["anyOf"][0]["type"] == "integer"
    assert properties["username"]["type"] == "string"
    assert properties["logged_in_at"]["anyOf"][0]["format"] == "date-time"


def test_custom_model_serializes_datetime_in_legacy_format() -> None:
    item = LoginRecordPublic(
        id=1,
        user_id=2,
        username="demo",
        logged_in_at=datetime(2026, 5, 23, 10, 11, 12),
    )

    payload = item.model_dump(mode="json")

    assert payload["logged_in_at"] == "2026-05-23T10:11:12+0000"
