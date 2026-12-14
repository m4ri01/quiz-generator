def can_manage_provider(user):
    return user.is_staff and user.has_perms(
        (
            "ai_providers.add_openroutersettings",
            "ai_providers.change_openroutersettings",
        )
    )
