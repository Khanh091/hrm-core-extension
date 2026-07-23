# HRM Chatbot API

`hrm_chatbot_api` is the internal HTTP/JSON boundary between a future FastAPI
AI service and Odoo 17 HR data. It authenticates internal calls, restores the
requested Odoo user context, validates input, resolves business names to Odoo
records, and delegates HR logic to `hrm_core_extension` services.

The module does not implement FastAPI, chatbot logic, RAG, generic ORM access,
attendance writes, or automatic time-off approval.

## Architecture

```text
FastAPI AI Service
        -> HTTP/JSON
hrm_chatbot_api
        -> non-sudo Odoo user environment
hrm_core_extension service layer
        -> ORM, access rights, record rules, multi-company rules
```

## Dependencies

- `base`
- `web`
- `hr`
- `hr_contract`
- `hr_holidays`
- `hr_attendance`
- `hrm_core_extension`

## Authentication and user context

Every endpoint requires `X-HRM-Chatbot-Key`. Except for `/health`, endpoints
also require `X-Odoo-User-Id` containing the ID of an active internal Odoo
user.

Odoo's superuser ID (`1`) is rejected because Odoo forces that environment
into superuser mode and would bypass record rules.

The API key is stored as the system parameter
`hrm_chatbot_api.internal_api_key`. Configure it from Odoo shell:

```python
env["ir.config_parameter"].sudo().set_param(
    "hrm_chatbot_api.internal_api_key",
    "change-me",
)
```

Only this technical parameter lookup uses `sudo()`. HR models and core
services run in a non-sudo environment for the requested user, restricted to
the user's main company. Access rights and record rules therefore remain in
force. Do not expose the API key or permit arbitrary clients to select user
IDs; the upstream service must authenticate its caller before forwarding the
mapped Odoo user ID.

## Response envelope

Success:

```json
{"success": true, "data": {}, "error": null}
```

Failure:

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "API_VALIDATION_ERROR",
    "message": "The request is invalid.",
    "details": {}
  }
}
```

Expected Odoo errors are mapped to HTTP 400, 403, 404, 409, or 422. Unexpected
errors return HTTP 500 without a traceback; the traceback is written only to
the Odoo server log.

## Endpoints

All routes use the prefix `/api/hrm/chatbot/v1`.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/health` | API health; user header is not required |
| GET | `/context/me` | Requested user, employee, company, language and timezone |
| POST | `/resolvers/employees` | Resolve employee by code, name or email |
| POST | `/resolvers/departments` | Resolve department by code or name |
| POST | `/resolvers/leave-types` | Resolve time-off type, including common aliases |
| GET | `/employees/me` | Current user's employee details |
| GET | `/employees/<employee_id>` | Accessible employee details |
| GET | `/departments` | List accessible departments |
| GET | `/departments/hierarchy` | Accessible department hierarchy |
| GET | `/departments/<department_id>` | Department details |
| GET | `/departments/<department_id>/manager` | Department manager |
| GET | `/departments/<department_id>/children` | Direct child departments |
| GET | `/departments/<department_id>/jobs` | Department jobs |
| GET | `/departments/<department_id>/employees` | Direct department employees |
| GET | `/contracts/me/active` | Current user's active contract |
| GET | `/contracts/me/expiry` | Current user's contract expiry |
| GET | `/employees/<employee_id>/contracts/active` | Employee active contract |
| GET | `/employees/<employee_id>/contracts/expiry` | Employee contract expiry |
| GET | `/contracts/expiring?days=30` | Contracts expiring in 0–365 days |
| GET | `/leaves/me/balances` | Current user's time-off balances |
| GET | `/leaves/me/requests?limit=20` | Current user's time-off requests |
| GET | `/employees/<employee_id>/leave-balances` | Employee balances |
| GET | `/employees/<employee_id>/leave-requests` | Employee requests |
| GET | `/leave-types` | Accessible active time-off types |
| POST | `/leaves/prepare` | Validate and preview without writing |
| POST | `/leaves` | Revalidate and create an unapproved request |
| GET | `/attendances/me/open` | Current user's open attendance |
| GET | `/attendances/me/summary` | Current user's attendance summary |
| GET | `/employees/<employee_id>/attendances/open` | Employee open attendance |
| GET | `/employees/<employee_id>/attendances/summary` | Employee summary |

Date query parameters and JSON date fields use ISO `YYYY-MM-DD`. Leave request
limits are 1–100; resolver limits are 1–20. Creating a leave requires
`"confirmed": true`; it never approves or validates the resulting record.

## Examples

PowerShell health check:

```powershell
$healthHeaders = @{ "X-HRM-Chatbot-Key" = "change-me" }
Invoke-RestMethod `
    -Uri "http://localhost:8069/api/hrm/chatbot/v1/health" `
    -Method Get `
    -Headers $healthHeaders
```

PowerShell user-context call:

```powershell
$headers = @{
    "X-HRM-Chatbot-Key" = "change-me"
    "X-Odoo-User-Id" = "2"
}
Invoke-RestMethod `
    -Uri "http://localhost:8069/api/hrm/chatbot/v1/employees/me" `
    -Method Get `
    -Headers $headers
```

Prepare a time-off request:

```powershell
$body = @{
    employee_id = $null
    leave_type_id = 1
    date_from = "2026-07-23"
    date_to = "2026-07-23"
    reason = "Personal matter"
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://localhost:8069/api/hrm/chatbot/v1/leaves/prepare" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body
```

Install or upgrade:

```powershell
python odoo-bin -c odoo.conf -d hrm_ai -i hrm_chatbot_api --stop-after-init
python odoo-bin -c odoo.conf -d hrm_ai -u hrm_chatbot_api --stop-after-init
```

## Reused core service contracts

- `hrm.employee.service`: current/basic employee and department employees
- `hrm.contract.service`: active contract, expiry, and expiring contracts
- `hrm.leave.service`: balances, requests, preview, and create
- `hrm.attendance.service`: open attendance and summary

This module adds read-only resolver services and
`hrm.chatbot.department.query.service`; it does not duplicate core HR write
logic.

## Current limitations and roadmap

- `include_children=true` for department employees returns
  `INCLUDE_CHILDREN_NOT_SUPPORTED` because the current core employee service
  accepts only one direct department ID.
- Confirmation is currently a boolean replay of the preview input. Replace it
  with a short-lived, signed confirmation token before exposing write actions
  beyond a trusted internal network.
- Replace API key plus user-ID forwarding with short-lived signed JWTs that bind
  identity, audience, expiry, company scope, and allowed actions.
- The upstream FastAPI service is responsible for authenticating the human user
  and securely mapping that identity to `X-Odoo-User-Id`.
