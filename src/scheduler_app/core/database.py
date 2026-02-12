# src/scheduler_app/core/database.py
import logging
from pathlib import Path
from typing import Optional, Type, TypeVar, Any

import sqlalchemy
from sqlalchemy import create_engine, select
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, scoped_session, selectinload
from sqlalchemy.inspection import inspect
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

logger = logging.getLogger(__name__)

# Create base for models
Base = declarative_base()

# Type variable for model classes
model_types = TypeVar('T', bound="Base")

# Default database path — inside the project's instance/ directory
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_DIR = _PROJECT_ROOT / "instance"
DEFAULT_DB_PATH = DEFAULT_DB_DIR / "scheduler.db"


class DatabaseManager:
    """
    Manages database connections, sessions, and CRUD operations.
    
    This class provides a centralized interface for database operations,
    including initialization, session management, and common CRUD methods.
    """
    
    def __init__(self, database_uri: Optional[str] = None):
        """
        Initialize the DatabaseManager.
        
        Args:
            database_uri: SQLAlchemy database URI. If None, will be set later via init_db()
        """
        self.engine: Optional[sqlalchemy.engine.Engine] = None
        self.SessionLocal: Optional[sessionmaker] = None
        self._scoped_session: Optional[scoped_session] = None
        
        if database_uri:
            self._create_engine(database_uri)
    
    def _create_engine(self, database_uri: str) -> None:
        """Create SQLAlchemy engine and session factory."""
        self.engine = create_engine(
            database_uri,
            echo=False,
            pool_pre_ping=True,
        )
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False
        )
        self._scoped_session = scoped_session(self.SessionLocal)
    
    def init_db(self, database_uri: Optional[str] = None) -> None:
        """
        Initialize the database for standalone (CLI) use.
        
        Args:
            database_uri: SQLAlchemy database URI. Defaults to SQLite in ~/.scheduler_app/
        """
        if database_uri is None:
            DEFAULT_DB_DIR.mkdir(parents=True, exist_ok=True)
            database_uri = f"sqlite:///{DEFAULT_DB_PATH}"
            logger.info(f"Using default database: {DEFAULT_DB_PATH}")
        
        # Ensure database directory exists for sqlite
        if database_uri.startswith('sqlite:///'):
            db_path = Path(database_uri.replace('sqlite:///', ''))
            db_path.parent.mkdir(parents=True, exist_ok=True)
            logger.info(f"Database path: {db_path}")
        
        self._create_engine(database_uri)
        logger.info("DatabaseManager initialized")
    
    def create_tables(self) -> None:
        """Create all tables defined in models."""
        if not self.engine:
            raise RuntimeError("Database engine not initialized. Call init_db() first.")
        
        import scheduler_app.models  # noqa: F401 - Ensure models are imported

        Base.metadata.create_all(self.engine)
        logger.info("Database tables created successfully")
    
    def drop_tables(self) -> None:
        """Drop all tables (use with caution!)."""
        if not self.engine:
            raise RuntimeError("Database engine not initialized")
        
        Base.metadata.drop_all(self.engine)
        logger.warning("All database tables dropped")
    
    def get_session(self) -> Session:
        """
        Get a new database session.
        
        Returns:
            Session: SQLAlchemy session instance
        """
        if not self._scoped_session:
            raise RuntimeError("Database not initialized. Call init_app() first.")
        
        return self._scoped_session()
    
    def close_session(self) -> None:
        """Close the current scoped session."""
        if self._scoped_session:
            self._scoped_session.remove()
    
    def _load_relationships(self, query, model_class: Type[model_types], load_relationships: bool = True):
        """
        Helper method to add relationship loading to a query.
        Loads relationships two levels deep so nested associations
        (e.g. Task -> TaskTag -> Tag) are available after session close.
        
        Args:
            query: SQLAlchemy query object
            model_class: The model class being queried
            load_relationships: Whether to load relationships
        
        Returns:
            Query with relationship loading options added
        """
        if not load_relationships:
            return query
        
        # Get all relationships for the model
        mapper = inspect(model_class)
        
        for relationship in mapper.relationships:
            base_attr = getattr(model_class, relationship.key)
            query = query.options(selectinload(base_attr))
            # Also load nested relationships (second level) as independent paths
            related_mapper = inspect(relationship.mapper.class_)
            for nested_rel in related_mapper.relationships:
                # Skip back-references to avoid circular loading
                if nested_rel.mapper.class_ is model_class:
                    continue
                query = query.options(
                    selectinload(base_attr).selectinload(
                        getattr(relationship.mapper.class_, nested_rel.key)
                    )
                )
        
        return query
    
    def _eager_load_object_relationships(self, obj: model_types, session: Session) -> None:
        """
        Eagerly load all relationships on an existing object.
        This ensures the object can be used even after the session closes.
        
        Args:
            obj: The object whose relationships should be loaded
            session: The session containing the object
        """
        mapper = inspect(type(obj))
        
        # Access each relationship to trigger loading while session is still open
        for relationship in mapper.relationships:
            try:
                # Access the relationship attribute to load it
                attr = getattr(obj, relationship.key)
                # If it's a list, access its length to ensure it's fully loaded
                if isinstance(attr, list):
                    len(attr)
            except Exception as e:
                logger.warning(f"Could not load relationship {relationship.key}: {e}")
    
    # ==================== CRUD Operations ====================
    
    def insert(self, obj: model_types, session: Optional[Session] = None, load_relationships: bool = True) -> Optional[model_types]:
        """
        Insert a single object into the database.
        
        Args:
            obj: SQLAlchemy model instance to insert
            session: Optional session. If None, creates a new one.
            load_relationships: If True, eagerly load all relationships before closing session
        
        Returns:
            The inserted object, or None if failed
        """
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            session.add(obj)
            session.commit()
            session.refresh(obj)  # Refresh to get generated IDs
            
            # Load all relationships before closing the session
            if load_relationships:
                self._eager_load_object_relationships(obj, session)
            
            logger.info(f"Inserted {type(obj).__name__} with id: {obj.id}")
            return obj
        except IntegrityError as e:
            session.rollback()
            logger.warning(f"Insert failed due to integrity error: {e}")
            # Attempt to modify existing record
            return self.modify(obj, session, load_relationships)
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Insert failed: {e}")
            return None
        finally:
            if close_session:
                session.close()
    
    def insert_many(self, objs: list[model_types], session: Optional[Session] = None, load_relationships: bool = True) -> bool:
        """
        Insert multiple objects into the database.
        
        Args:
            objs: List of SQLAlchemy model instances
            session: Optional session. If None, creates a new one.
            load_relationships: If True, eagerly load all relationships before closing session
        
        Returns:
            True if all inserts succeeded, False otherwise
        """
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            session.add_all(objs)
            session.commit()
            for obj in objs:
                session.refresh(obj)
                # Load all relationships before closing the session
                if load_relationships:
                    self._eager_load_object_relationships(obj, session)
            logger.info(f"Inserted {len(objs)} records")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Bulk insert failed: {e}")
            return False
        finally:
            if close_session:
                session.close()
    
    def modify(self, obj: model_types, session: Optional[Session] = None, load_relationships: bool = True) -> Optional[model_types]:
        """
        Update an existing record or insert if not found.
        
        Uses SQLAlchemy's merge() which handles both update and insert.
        
        Args:
            obj: SQLAlchemy model instance
            session: Optional session. If None, creates a new one.
            load_relationships: If True, eagerly load all relationships before closing session
        
        Returns:
            The merged object, or None if failed
        """
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            merged_obj = session.merge(obj)
            session.commit()
            session.refresh(merged_obj)
            
            # Load all relationships before closing the session
            if load_relationships:
                self._eager_load_object_relationships(merged_obj, session)
            
            logger.info(f"Modified {type(merged_obj).__name__} with id: {merged_obj.id}")
            return merged_obj
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Modify failed: {e}")
            return None
        finally:
            if close_session:
                session.close()
    
    def delete(self, obj: model_types, session: Optional[Session] = None) -> bool:
        """
        Delete a record from the database.
        
        Args:
            obj: SQLAlchemy model instance to delete
            session: Optional session. If None, creates a new one.
        
        Returns:
            True if deletion succeeded, False otherwise
        """
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            # Find existing record by primary key with relationships loaded
            existing = self.find_by_pk(obj, session, load_relationships=True)
            
            if not existing:
                logger.warning(f"Delete failed: Record not found")
                return False
            
            session.delete(existing)
            session.commit()
            logger.info(f"Deleted {type(obj).__name__} with id: {obj.id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Delete failed: {e}")
            return False
        finally:
            if close_session:
                session.close()
    
    def find_by_pk(
        self, 
        obj: model_types, 
        session: Optional[Session] = None,
        load_relationships: bool = True
    ) -> Optional[model_types]:
        """
        Find an existing record by primary key.
        
        Args:
            obj: Model instance containing primary key values
            session: Optional session. If None, creates a new one.
            load_relationships: If True, eagerly load all relationships
        
        Returns:
            Existing record or None if not found
        """
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            model_class = type(obj)
            mapper = inspect(model_class)
            
            # Extract primary key values
            pk_attrs = {key.name: getattr(obj, key.name) for key in mapper.primary_key}
            
            # Build query
            query = session.query(model_class).filter_by(**pk_attrs)
            
            # Add relationship loading
            query = self._load_relationships(query, model_class, load_relationships)
            
            existing = query.first()
            return existing
        finally:
            if close_session:
                session.close()
    
    def find_by_attr(
        self,
        model_class: Type[model_types],
        attr_values: dict[str, Any],
        session: Optional[Session] = None,
        load_relationships: bool = True
    ) -> Optional[model_types]:
        """
        Find a record by specific attributes.
        
        Args:
            model_class: The SQLAlchemy model class to query
            attr_values: Dictionary of attribute names and values
            session: Optional session. If None, creates a new one.
            load_relationships: If True, eagerly load all relationships
        
        Returns:
            The matching record or None if not found
        """
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            query = session.query(model_class).filter_by(**attr_values)
            
            # Add relationship loading
            query = self._load_relationships(query, model_class, load_relationships)
            
            existing = query.first()
            
            if existing:
                return existing
            else:
                logger.warning(f"No {model_class.__name__} found with attributes: {attr_values}")
                return None
        finally:
            if close_session:
                session.close()
    
    def find_all(
        self,
        model_class: Type[model_types] | list[Type[model_types]],
        filters: Optional[dict[str, Any]] = None,
        session: Optional[Session] = None,
        load_relationships: bool = True
    ) -> list[model_types]:
        """
        Find all records matching optional filters.
        
        Args:
            model_class: The SQLAlchemy model class to query (or list of classes)
            filters: Optional dictionary of filter conditions
            session: Optional session. If None, creates a new one.
            load_relationships: If True, eagerly load all relationships
        
        Returns:
            List of matching records
        """
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            if not isinstance(model_class, list):
                model_class = [model_class]
            
            results = []

            for model in model_class:
                query = session.query(model)
                
                if filters:
                    query = query.filter_by(**filters)
                
                # Add relationship loading
                query = self._load_relationships(query, model, load_relationships)
            
                results += query.all()
            return results
        finally:
            if close_session:
                session.close()
    
    def get_by_id(
        self,
        model_class: Type[model_types],
        id_value: Any,
        session: Optional[Session] = None,
        load_relationships: bool = True
    ) -> Optional[model_types]:
        """
        Convenience method to get a record by its ID.
        
        Args:
            model_class: The SQLAlchemy model class to query
            id_value: The ID value to search for
            session: Optional session. If None, creates a new one.
            load_relationships: If True, eagerly load all relationships
        
        Returns:
            The matching record or None if not found
        """
        return self.find_by_attr(
            model_class, 
            {"id": id_value}, 
            session, 
            load_relationships
        )
    
    def generate_new_id(
        self,
        model_class: Type[model_types],
        session: Optional[Session] = None,
    ) -> str:
        """
        Generate a new sequential ID for any model type.
        
        ID Format:
        - Task: "task_T{n}"
        - Tag: "tag_G{n}"
        - TaskTag: "tt_A{n}"
        - UserPreferences: "pref_P{n}"
        
        Args:
            model_class: The model class to generate ID for
            session: Optional session. If None, creates a new one.
        
        Returns:
            New ID string (e.g., "task_T1")
        """
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            id_config = {
                "Task": "task_T",
                "Tag": "tag_G",
                "TaskTag": "tt_A",
                "Event": "ev_E",
            }
            
            if model_class.__name__ not in id_config:
                raise ValueError(f"Unsupported model class: {model_class.__name__}")
            
            prefix = id_config[model_class.__name__]
            
            query = select(model_class.id)
            existing_ids = session.scalars(query).all()
            
            numbers = []
            for id_str in existing_ids:
                try:
                    num_part = id_str.split("_")[-1][1:]
                    num = int(num_part)
                    numbers.append(num)
                except (ValueError, IndexError):
                    continue
            
            next_num = max(numbers) + 1 if numbers else 1
            return f"{prefix}{next_num}"
            
        finally:
            if close_session:
                session.close()


# Global instance
db_manager = DatabaseManager()


def init_database(database_uri: Optional[str] = None) -> DatabaseManager:
    """
    Initialize and return the global DatabaseManager for CLI use.
    
    Args:
        database_uri: Optional database URI. Defaults to SQLite in ~/.scheduler_app/
    
    Returns:
        DatabaseManager instance
    """
    db_manager.init_db(database_uri)
    db_manager.create_tables()
    return db_manager