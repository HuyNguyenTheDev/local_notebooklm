"""Import every table. A process that uses the database without the API needs all of them."""

import backend.modules.auth.models
import backend.modules.chat.models
import backend.modules.documents.models
import backend.modules.study.models
import backend.modules.usage.models
import backend.modules.workspaces.models  # noqa: F401
