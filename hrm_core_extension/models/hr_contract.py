# -*- coding: utf-8 -*-

import logging

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression

_logger = logging.getLogger(__name__)


class HrContract(models.Model):
    _inherit = "hr.contract"
    _description = "Contract with HRM Core Information"

    contract_code = fields.Char(
        string="Contract Code",
        required=True,
        index=True,
        copy=False,
        default="New",
    )
    contract_category = fields.Selection(
        selection=[
            ("probation", "Probation"),
            ("fixed_term", "Fixed-term"),
            ("indefinite", "Indefinite"),
            ("internship", "Internship"),
            ("collaborator", "Collaborator"),
        ],
        string="Contract Category",
        required=True,
        default="fixed_term",
        tracking=True,
    )
    expiry_warning_days = fields.Integer(
        string="Expiry Warning Days",
        required=True,
        default=30,
    )
    remaining_days = fields.Integer(
        string="Remaining Days",
        compute="_compute_expiry_status",
    )
    is_expiring_soon = fields.Boolean(
        string="Expiring Soon",
        compute="_compute_expiry_status",
        search="_search_is_expiring_soon",
    )
    last_expiry_warning_date = fields.Date(
        string="Last Expiry Warning Date",
        copy=False,
        readonly=True,
    )

    _sql_constraints = [
        (
            "contract_code_company_uniq",
            "unique(company_id, contract_code)",
            "Contract code must be unique per company.",
        ),
        (
            "expiry_warning_days_non_negative",
            "CHECK(expiry_warning_days >= 0)",
            "Expiry warning days cannot be negative.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            if not values.get("contract_code") or values["contract_code"] == "New":
                values["contract_code"] = (
                    self.env["ir.sequence"].next_by_code("hrm.contract") or "New"
                )
        return super().create(vals_list)

    def write(self, values):
        if "date_end" in values:
            values = dict(values, last_expiry_warning_date=False)
        return super().write(values)

    @api.constrains("company_id", "contract_code")
    def _check_contract_code_unique(self):
        for contract in self.filtered("contract_code"):
            if self.search_count(
                [
                    ("id", "!=", contract.id),
                    ("company_id", "=", contract.company_id.id),
                    ("contract_code", "=", contract.contract_code),
                ],
                limit=1,
            ):
                raise ValidationError(_("Contract code must be unique per company."))

    @api.depends("date_end", "expiry_warning_days", "state")
    def _compute_expiry_status(self):
        today = fields.Date.context_today(self)
        for contract in self:
            if not contract.date_end:
                contract.remaining_days = False
                contract.is_expiring_soon = False
                continue
            remaining_days = (contract.date_end - today).days
            contract.remaining_days = remaining_days
            contract.is_expiring_soon = (
                contract.state == "open"
                and 0 <= remaining_days <= contract.expiry_warning_days
            )

    @api.model
    def _search_is_expiring_soon(self, operator, value):
        if operator not in ("=", "!=") or not isinstance(value, bool):
            raise ValueError(_("Unsupported search for Expiring Soon."))
        today = fields.Date.context_today(self)
        candidates = self.search(
            [
                ("state", "=", "open"),
                ("date_end", "!=", False),
                ("date_end", ">=", today),
            ]
        )
        matching_ids = candidates.filtered(
            lambda contract: (
                contract.date_end - today
            ).days
            <= contract.expiry_warning_days
        ).ids
        positive = (operator == "=" and value) or (operator == "!=" and not value)
        return [("id", "in" if positive else "not in", matching_ids)]

    @api.constrains("date_start", "date_end", "trial_date_end")
    def _check_hrm_contract_dates(self):
        for contract in self:
            if contract.trial_date_end and contract.trial_date_end < contract.date_start:
                raise ValidationError(
                    _("Trial end date cannot be earlier than contract start date.")
                )
            if (
                contract.trial_date_end
                and contract.date_end
                and contract.trial_date_end > contract.date_end
            ):
                raise ValidationError(
                    _("Trial end date cannot be later than contract end date.")
                )

        # The standard hr.contract _check_dates constraint validates date_end.

    @api.constrains("employee_id", "state", "date_start", "date_end")
    def _check_running_contract_overlap(self):
        for contract in self.filtered(
            lambda item: item.state == "open" and item.employee_id
        ):
            domain = [
                ("id", "!=", contract.id),
                ("employee_id", "=", contract.employee_id.id),
                ("company_id", "=", contract.company_id.id),
                ("state", "=", "open"),
                "|",
                ("date_end", "=", False),
                ("date_end", ">=", contract.date_start),
            ]
            if contract.date_end:
                domain = expression.AND(
                    [domain, [("date_start", "<=", contract.date_end)]]
                )
            if self.search_count(domain):
                raise ValidationError(
                    _(
                        "Running contracts for employee %(employee)s cannot overlap.",
                        employee=contract.employee_id.name,
                    )
                )

    def _get_expiry_activity_user(self):
        self.ensure_one()
        if self.hr_responsible_id:
            return self.hr_responsible_id
        if self.employee_id.parent_id.user_id:
            return self.employee_id.parent_id.user_id
        manager_group = self.env.ref("hr.group_hr_manager")
        return self.env["res.users"].search(
            [
                ("groups_id", "in", manager_group.id),
                ("company_ids", "in", self.company_id.id),
                ("share", "=", False),
            ],
            limit=1,
        )

    @api.model
    def cron_notify_expiring_contracts(self):
        contracts = self.search(
            [
                ("state", "=", "open"),
                ("date_end", "!=", False),
                ("last_expiry_warning_date", "=", False),
            ]
        ).filtered("is_expiring_soon")
        today = fields.Date.context_today(self)
        notified = 0
        for contract in contracts:
            responsible = contract._get_expiry_activity_user()
            if not responsible:
                _logger.warning(
                    "No expiry warning recipient for contract %s", contract.contract_code
                )
                continue
            note = _(
                "Contract %(code)s for %(employee)s expires on %(date)s "
                "(%(days)s days remaining).",
                code=contract.contract_code,
                employee=contract.employee_id.name,
                date=contract.date_end,
                days=contract.remaining_days,
            )
            contract.activity_schedule(
                "mail.mail_activity_data_todo",
                date_deadline=contract.date_end,
                summary=_("Contract expiry warning"),
                note=note,
                user_id=responsible.id,
            )
            contract.last_expiry_warning_date = today
            notified += 1
        _logger.info("Created %s contract expiry warning activities", notified)
        return notified
