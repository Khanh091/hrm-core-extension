# HRM Core Extension

## Purpose

`hrm_core_extension` is the reusable HRM business foundation for Odoo 17
Community. It extends Odoo's standard HR models and deliberately does not
create a parallel HR system or any AI/chatbot endpoint.

## Dependencies

`hr`, `hr_contract`, `hr_holidays`, `hr_attendance`, and `mail`.

## Extended models and fields

- `hr.employee`: `employee_code`, `employment_status`, `personal_email`,
  `join_date`, `resignation_date`, and emergency contact fields.
- `hr.department`: `department_code`, `description`.
- `hr.contract`: `contract_code`, `contract_category`,
  `expiry_warning_days`, `remaining_days`, `is_expiring_soon`, and
  `last_expiry_warning_date`. `trial_date_end` is reused from Odoo.
- `hr.leave`: `request_code`, stored related `employee_department_id`, and
  future-facing `chatbot_created`.
- `hr.attendance`: notes and manual-adjustment audit fields.

The module reuses the standard Paid, Sick, and Unpaid time-off types instead
of creating equivalent duplicates.

## Public service contract

- `hrm.employee.service`: `get_current_employee`,
  `get_employee_basic_info`, `list_department_employees`.
- `hrm.contract.service`: `get_employee_active_contract`,
  `get_employee_contract_expiry`, `list_expiring_contracts`.
- `hrm.leave.service`: `get_employee_leave_balance`,
  `get_employee_leave_requests`, `prepare_leave_request`,
  `create_leave_request`.
- `hrm.attendance.service`: `get_employee_attendance_summary`,
  `get_employee_open_attendance`.

Service results contain only dictionaries/lists and safe scalar values. They
use normal ORM access checks and never use `sudo()`.

## Security

The optional HRM Employee, HRM Manager, and HRM Administrator groups imply
standard Odoo groups. No extra ACL or record rule widens access to standard HR
models. Standard HR, Contract, Time Off, and Attendance rules remain decisive.

## Contract expiry cron

`HRM: Notify Expiring Contracts` runs daily and creates one To Do activity per
expiry window. The recipient is HR Responsible, then the employee manager,
then an HR Manager. Updating the contract end date resets the warning marker.
No external email is sent.

## Install and upgrade

```powershell
python .\odoo-bin -c .\odoo.conf -d hrm_ai -i hrm_core_extension --stop-after-init
python .\odoo-bin -c .\odoo.conf -d hrm_ai -u hrm_core_extension --stop-after-init
```

## Odoo shell examples

```python
employee_service = env["hrm.employee.service"]
employee_service.get_current_employee()

contract_service = env["hrm.contract.service"]
contract_service.get_employee_contract_expiry()

leave_service = env["hrm.leave.service"]
leave_service.get_employee_leave_balance()

attendance_service = env["hrm.attendance.service"]
attendance_service.get_employee_open_attendance()
```

## Not implemented

Chatbot, HTTP/API controllers, FastAPI, Ollama/Qwen, RAG, pgvector, OWL/JS,
payroll, and chatbot check-in/check-out are out of scope.

## Future chatbot integration

A later AI module can call these services through the Odoo environment. The
future layer should keep authentication and record rules intact, use
`prepare_leave_request` for confirmation previews, and call
`create_leave_request` only after explicit user confirmation.
