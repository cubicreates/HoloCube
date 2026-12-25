# Sidebar-Powered Strix Stack Playbook: FastAPI & Django

**Scope:** `localhost` / authorized staging only.

## High-Yield Checks
1. **Missing Auth Dependencies / Decorators:** Audit FastAPI routes for missing `Depends(get_current_user)` / role dependencies and Django views for missing `@login_required` / `permission_classes`.
2. **Object-Level Authorization (IDOR):** Verify queries filter by `owner=request.user` or `tenant_id` rather than bare `get_object_or_404(Model, pk=id)`.
3. **Mass Assignment & Over-Posting:** Check Pydantic models / DRF serializers for writable privileged fields (`is_staff`, `role`, `plan`, `balance`).
4. **SQL / Template / Command Injection:** Audit `.raw()`, `extra()`, `text(f"...")`, `mark_safe()`, Jinja `|safe`, and `subprocess(..., shell=True)`.
5. **Debug & OpenAPI Exposure:** Confirm `DEBUG=False`, stack traces suppressed, and admin/docs endpoints protected in staging/prod configs.
