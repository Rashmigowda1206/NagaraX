from typing import Any, Optional
from sqlalchemy.types import Text, TypeDecorator

try:
    from geoalchemy2 import Geometry as PostGISGeometry
except ImportError:  # pragma: no cover
    PostGISGeometry = None


class SpatialGeometry(TypeDecorator):
    """
    Dual-dialect spatial column.
    Uses PostGIS GEOMETRY(type, 4326) on PostgreSQL and WKT Text on SQLite
    so the exact same ORM models work in production PostGIS and local SQLite dev mode.
    """

    impl = Text
    cache_ok = True

    def __init__(self, geometry_type: str = "GEOMETRY", srid: int = 4326):
        super().__init__()
        self.geometry_type = geometry_type
        self.srid = srid

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and PostGISGeometry is not None:
            return dialect.type_descriptor(
                PostGISGeometry(geometry_type=self.geometry_type, srid=self.srid)
            )
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: Any, dialect) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, str):
            return value
        # Accept Shapely geometry objects cleanly
        if hasattr(value, "wkt"):
            if dialect.name == "postgresql":
                return f"SRID={self.srid};{value.wkt}"
            return value.wkt
        return str(value)

    def process_result_value(self, value: Any, dialect) -> Optional[str]:
        if value is None:
            return None
        return str(value)
