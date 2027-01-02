{
    "name": "AI ERP Agent",
    "version": "18.0.2.0.1",
    "summary": "Read-only GitHub repository analysis with an AI assistant",
    "depends": ["web"],
    "external_dependencies": {"python": ["requests", "cryptography"]},
    "data": ["security/ir.model.access.csv", "views/ai_repo_views.xml"],
    "assets": {"web.assets_backend": [
        "ai_erp_agent/static/src/chat.js", "ai_erp_agent/static/src/chat.xml"]},
    "application": True,
    "license": "LGPL-3",
}
