from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.orm import relationship

from ..base import BaseModel

class TaskTag(BaseModel):
    __tablename__ = "task_tags"
    
    task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    tag_id = Column(String, ForeignKey("tags.id"), nullable=False)
    
    task = relationship("Task", back_populates="tags")
    tag = relationship("Tag", back_populates="tasks")

    def __repr__(self):
        return f"{super().__repr__()} Task {self.task_id} - Tag {self.tag_id}>"
    
    def to_dict(self) -> dict:
        return {
            **super().to_dict(),
            "task_id": self.task_id,
            "tag_id": self.tag_id
        }