{
    "name": "HRM Chatbot Web",
    "version": "17.0.1.0.0",
    "category": "Human Resources",
    "summary": "Floating AI chatbot interface for Odoo HRM",
    "description": """
Streaming HRM chatbot interface and authenticated Odoo-to-FastAPI SSE proxy.
    """,
    "depends": [
        "base",
        "web",
        "hr",
        "hrm_chatbot_api",
    ],
    "data": [
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "hrm_chatbot_web/static/src/js/chatbot_message_utils.js",
            "hrm_chatbot_web/static/src/js/sse_parser.js",
            "hrm_chatbot_web/static/src/js/chatbot_service.js",
            "hrm_chatbot_web/static/src/js/chatbot_root.js",
            "hrm_chatbot_web/static/src/xml/chatbot_templates.xml",
            "hrm_chatbot_web/static/src/scss/chatbot.scss",
        ],
    },
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
