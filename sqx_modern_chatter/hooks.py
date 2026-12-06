def uninstall_hook(env):
    """Leaves no data behind: chatter pins and settings are removed."""
    env.cr.execute(
        "UPDATE mail_message SET pinned_at = NULL "
        "WHERE pinned_at IS NOT NULL AND model != 'discuss.channel'"
    )
    env["ir.config_parameter"].sudo().search([
        ("key", "=like", "sqx_modern_chatter.%"),
    ]).unlink()
