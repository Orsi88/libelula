"""Imports every module's models so Base.metadata (and Alembic) sees all tables."""
from app.audit import models as audit  # noqa: F401
from app.auth import models as auth  # noqa: F401
from app.collection import models as collection  # noqa: F401
from app.devices import models as devices  # noqa: F401
from app.images import models as images  # noqa: F401
from app.ml_models import models as ml_models  # noqa: F401
from app.occurrences import models as occurrences  # noqa: F401
from app.organizations import models as organizations  # noqa: F401
from app.projects import models as projects  # noqa: F401
from app.reports import models as reports  # noqa: F401
from app.users import models as users  # noqa: F401
