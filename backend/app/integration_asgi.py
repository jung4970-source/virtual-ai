"""
Test-only ASGI entrypoint for serialized memory operations.

Do not use as the production entrypoint without
separate approval and regression testing.
"""

from app import main as main_module
import app.memory_admin_api as memory_admin_module

from app.memory_extractor_serialized import (
    extract_and_save_memories_serialized,
)
from app.memory_apply_serialized import (
    apply_approved_memory_change_serialized,
)

# /chat resolves this global at request time.
main_module.extract_and_save_memories = (
    extract_and_save_memories_serialized
)

# The existing authenticated admin endpoint resolves
# this global at request time.
memory_admin_module.apply_approved_memory_change = (
    apply_approved_memory_change_serialized
)

app = main_module.app