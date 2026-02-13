from pydantic import model_validator

from ..utils.helpers import validate_hex_color

from .base import BaseSchema

class TagSchema(BaseSchema):
    name: str
    color: str = "#6B7280"

    @model_validator(mode="before")
    def validate_fields(cls, values):
        errors = []
        name = values.get("name")
        color = values.get("color", "#6B7280")

        if not name or not name.strip():
            errors.append("Tag name is required.")
        elif len(name) > 50:
            errors.append("Tag name must be at most 50 characters.")
        
        if not validate_hex_color(color):
            errors.append(f"Invalid hex color: {color}")

        if errors:
            raise ValueError("; ".join(errors))
        return values