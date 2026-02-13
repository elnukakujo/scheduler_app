from typing import Optional
from pydantic import ValidationError
import logging
logger = logging.getLogger(__name__)

from ..core import db_manager
from ..models import Tag
from ..schemas import TagSchema

class TagService:
    """Handles all tag-related operations."""

    def __init__(self):
        self.db = db_manager

    # ── Create ─────────────────────────────────────────────────────────
    def create_tag(self, data: TagSchema, as_dict: bool = False) -> Optional[Tag | dict]:
        """Create a new tag."""
        if existing_tag := self.get_tag_by_name(data.name):
            logger.warning(f"Tag with name '{data.name}' already exists. Skipping creation.")
            return existing_tag.to_dict() if as_dict else existing_tag

        tag = Tag(
            id=self.db.generate_new_id(Tag),
            **data.model_dump(exclude_none=True)
        )

        result = self.db.insert(tag)
        
        if result:
            logger.info(f"Successfully created new tag with ID: {result.id}")
        else:
            logger.error(f"Failed to create new tag with ID: {tag.id}")
            return None

        return result.to_dict() if as_dict else result

    # ── Read ───────────────────────────────────────────────────────────
    def get_tag_by_id(self, tag_id: str, as_dict: bool = False) -> Optional[Tag | dict]:
        """Get a tag by ID."""
        tag = self.db.find_by_attr(
            Tag,
            {"id": tag_id}
        )
        if not tag:
            logger.warning(f"Tag with ID {tag_id} not found.")
            return None
        return tag.to_dict() if as_dict else tag

    def get_tag_by_name(self, name: str, as_dict: bool = False) -> Optional[Tag | dict]:
        """Get a tag by name."""
        tag = self.db.find_by_attr(Tag, {"name": name})
        if not tag:
            logger.warning(f"Tag with name {name} not found.")
            return None
        return tag.to_dict() if as_dict else tag

    def list_tags(self, as_dict: bool = False) -> list[Tag]:
        """List all tags."""
        tags = self.db.find_all(Tag)
        if not tags:
            logger.info("No tags found in the database.")
            return []
        tags.sort(key=lambda t: t.name.lower())
        return [t.to_dict() for t in tags] if as_dict else tags

    # ── Update ─────────────────────────────────────────────────────────
    def update_tag(self, tag_id: str, data: TagSchema, as_dict: bool = False) -> Optional[Tag | dict]:
        """Update an existing tag."""
        existing_tag = self.get_tag_by_id(tag_id)
        if not existing_tag:
            logger.warning(f"Tag with ID {tag_id} not found for update. Skipping ...")
            return None

        tag = Tag(
            id = existing_tag.id,
            **data.model_dump(exclude_none=True)
        )

        result = self.db.modify(tag)

        if result:
            logger.info(f"Updated Tag item successfully: {tag.id}")
        else:
            logger.error(f"Failed to update Tag item: {tag.id}")
            return None

        return result.to_dict() if as_dict else result
    
    # ── Delete ─────────────────────────────────────────────────────────
    def delete_tag(self, tag_id: str) -> bool:
        """Delete a tag by ID (cascade removes task associations)."""
        tag = self.db.find_by_attr(Tag, {"id": tag_id})
        if not tag:
            logger.warning(f"Tag with ID {tag_id} not found for deletion. Skipping ...")
            return False
        
        result = self.db.delete(tag)

        if result:
            logger.info(f"Deleted Tag with ID: {tag_id}")
        else:
            logger.error(f"Failed to delete Tag with ID: {tag_id}")
        
        return result