from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    hrm_chatbot_enabled = fields.Boolean(
        string="Enable HRM Chatbot",
        config_parameter="hrm_chatbot_web.enabled",
        default=True,
    )
    hrm_chatbot_fastapi_base_url = fields.Char(
        string="FastAPI Base URL",
        config_parameter="hrm_chatbot_web.fastapi_base_url",
        default="http://localhost:8000",
    )
    hrm_chatbot_fastapi_timeout = fields.Integer(
        string="Legacy FastAPI Timeout (seconds)",
        config_parameter="hrm_chatbot_web.fastapi_timeout",
        default=300,
    )
    hrm_chatbot_fastapi_connect_timeout = fields.Integer(
        string="FastAPI Connect Timeout (seconds)",
        config_parameter="hrm_chatbot_web.fastapi_connect_timeout",
        default=10,
    )
    hrm_chatbot_fastapi_stream_timeout = fields.Integer(
        string="FastAPI Stream Timeout (seconds)",
        config_parameter="hrm_chatbot_web.fastapi_stream_timeout",
        default=300,
    )
