from pydantic import BaseModel, model_validator

class BaseSchema(BaseModel):
    pass
    @model_validator(mode="before")
    def validate_fields(cls, values):
        return values