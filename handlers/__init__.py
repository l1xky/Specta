"""Register all bot handlers."""
from . import (
    admin_panel,
    admin_proxy_handlers,
    admin_user_handlers,
    callbacks,
    gates_handlers,
    profile_handlers,
    tools_handlers,
    user_handlers,
)


def register_all(bot):
    callbacks.register(bot)
    user_handlers.register(bot)
    gates_handlers.register(bot)
    profile_handlers.register(bot)
    tools_handlers.register(bot)
    admin_proxy_handlers.register(bot)
    admin_user_handlers.register(bot)
    admin_panel.register(bot)
