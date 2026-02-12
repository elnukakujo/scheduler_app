from sqlalchemy import Column, String
from sqlalchemy.orm import relationship

from .base import BaseModel

class Tag(BaseModel):
    __tablename__ = "tags"
    
    name = Column(String(50), unique=True, nullable=False)
    color = Column(String(7), default="#6B7280")
    
    tasks = relationship("TaskTag", back_populates="tag")

    def __repr__(self):
        return f"{super().__repr__()} {self.name}>"
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "color": self.color
        }