from sqlalchemy import Column, String

from ..core import Base


class BaseModel(Base):
    __abstract__ = True

    id = Column(String, primary_key=True, unique=True, nullable=False)

    def __repr__(self):
        return f"<{self.__class__.__name__} {self.id}:"
    
    def to_dict(self) -> dict:
        """Convert model instance to dictionary."""
        return {
            "id": self.id
        }