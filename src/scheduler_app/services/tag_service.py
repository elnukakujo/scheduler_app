"""Service layer for Tag CRUD and business logic."""

import logging
from typing import Optional

from pydantic import ValidationError

from ..core.database import db_manager
from ..models.tag import Tag
from ..schemas.tag import TagSchema

logger = logging.getLogger(__name__)


class TagService:
    """Handles all tag-related operations."""

    def __init__(self):
        self.db = db_manager

    def create_tag(self, payload: dict) -> Optional[Tag]:
        """Create a new tag."""
        try:
            schema = TagSchema.model_validate(payload)
        except ValidationError as exc:
            logger.warning(f"Validation errors: {exc}")
            return None

        # Check for duplicate name
        existing = self.db.find_by_attr(Tag, {"name": schema.name.strip()})
        if existing:
            logger.warning(f"Tag '{schema.name}' already exists.")
            return None

        new_id = self.db.generate_new_id(Tag)
        tag = Tag(
            id=new_id,
            name=schema.name.strip(),
            color=schema.color,
        )
        return self.db.insert(tag)

    def get_tag(self, tag_id: str) -> Optional[Tag]:
        """Get a tag by ID."""
        return self.db.get_by_id(Tag, tag_id)

    def get_tag_by_name(self, name: str) -> Optional[Tag]:
        """Get a tag by name."""
        return self.db.find_by_attr(Tag, {"name": name})

    def list_tags(self) -> list[Tag]:
        """List all tags."""
        tags = self.db.find_all(Tag)
        tags.sort(key=lambda t: t.name.lower())
        return tags

    def update_tag(self, tag_id: str, updates: dict) -> Optional[Tag]:
        """Update an existing tag."""
        tag = self.get_tag(tag_id)
        if not tag:
            return None

        merged = {
            "name": tag.name,
            "color": tag.color,
        }
        merged.update({k: v for k, v in updates.items() if v is not None})

        try:
            schema = TagSchema.model_validate(merged)
        except ValidationError as exc:
            logger.warning(f"Validation errors: {exc}")
            return None

        if "name" in updates:
            # Check for duplicate name (excluding self)
            existing = self.db.find_by_attr(Tag, {"name": schema.name.strip()})
            if existing and existing.id != tag_id:
                logger.warning(f"Tag name '{schema.name}' already taken.")
                return None
            tag.name = schema.name.strip()

        if "color" in updates:
            tag.color = schema.color

        return self.db.modify(tag)

    def delete_tag(self, tag_id: str) -> bool:
        """Delete a tag by ID (cascade removes task associations)."""
        tag = self.get_tag(tag_id)
        if not tag:
            return False
        return self.db.delete(tag)
