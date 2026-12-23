# Case GD-01 · Duplicate approval requests

## Decision rule

An approval stands for the lifetime of this demo. Each employee may have one pending request or one standing approval per resource. Either state blocks another submission. A decline or cancellation leaves the person free to apply again.

## Observation and impact

The first implementation looked only for requests without a decision. Once a reviewer approved a request, the system treated the resource as available again. The same employee could open a second review for an already approved resource. That produced redundant work and could leave two different decisions for one resource. The app records decisions only, so this observation concerns record integrity.

## Change

The submission transaction in [access.py](../app/access.py) checks the person and the resource together. It considers both a pending entry and an approval to be active. The check and insert share one SQLite write transaction. The browser also labels unavailable options. The server makes the final decision even when the display is out of date.

## Verification

The first run of five focused cases produced one failure. The approval case expected a conflict and received a created response. The regression suite now checks both the response and the resulting history.

| Existing record | Next request | Initial status | Final status |
| --- | --- | --- | --- |
| Pending | Same person, same resource | 409 | 409 |
| Approved | Same person, same resource | **201** | **409** |
| Declined | Same person, same resource | 201 | 201 |
| Cancelled | Same person, same resource | 201 | 201 |
| Pending | Different person, same resource | 201 | 201 |

201 means a new record was created. 409 means the current state prevented a duplicate. See [the original five-case run](initial.xml), [the complete local run](verified.xml) and [the tests](../tests/test_history.py). Machine names were removed from the exported XML.

Run the focused cases from the repository root with the project environment active.

```bash
python -m pytest tests/test_history.py -k "request_again_after_outcome or colleagues_can_request_the_same_resource or no_duplicate_pending_request" -v
```

The companion concurrency test uses two independent SQLite connections and a barrier. Either reviewer can finish first. The persisted actor and decision must match the one successful operation.

## How to explain the fix

- **Why keep prior records?** A decline last week and an approval today are different decisions. Keeping both lets the requester see what changed.
- **Why enforce this in the database transaction?** Two open forms can describe the same old state. The writer rechecks the state before saving.
- **What changes if approvals expire?** The data model needs an end time or an explicit revocation event. The eligibility rule would then consider only active approvals. The current lab assumes no expiry for approvals. Login sessions expire independently.

## Reference map

These labels describe the control each test exercises. They are not severity scores or a claim that every weakness was present.

| Area | Evidence | Reference |
| --- | --- | --- |
| Ownership and reviewer separation | [Role tests](../tests/test_roles.py) | [OWASP A01:2025](https://owasp.org/Top10/2025/A01_2025-Broken_Access_Control/) · [CWE-863](https://cwe.mitre.org/data/definitions/863.html) |
| Authentication, expiry and logout | [Session tests](../tests/test_sessions.py) | [OWASP A07:2025](https://owasp.org/Top10/2025/A07_2025-Authentication_Failures/) · [Session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) |
| Browser write controls | [Session tests](../tests/test_sessions.py) | [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) · [CWE-352](https://cwe.mitre.org/data/definitions/352.html) |
| Form constraints | [Form tests](../tests/test_forms.py) | [CWE-20](https://cwe.mitre.org/data/definitions/20.html) |
| Approval lifecycle and concurrent decisions | [History tests](../tests/test_history.py) | [CWE-841](https://cwe.mitre.org/data/definitions/841.html) · [CWE-362](https://cwe.mitre.org/data/definitions/362.html) |
