from __future__ import annotations

from ..models import Tenant


class TenantStore:
    """Per-tenant governance config: budget cap, autonomy threshold, brand voice,
    banned claims. In-process; Postgres later. Unknown tenant -> safe defaults
    (no budget cap, copilot reviews everything).
    """

    def __init__(self) -> None:
        self._tenants: dict[str, Tenant] = {}

    def get(self, tenant_id: str) -> Tenant:
        return self._tenants.get(tenant_id) or Tenant(id=tenant_id, name=tenant_id)

    def upsert(self, tenant_id: str, **cfg) -> Tenant:
        data = self.get(tenant_id).model_dump()
        data.update({k: v for k, v in cfg.items() if v is not None})
        data["id"] = tenant_id
        data.setdefault("name", tenant_id)
        tenant = Tenant(**data)
        self._tenants[tenant_id] = tenant
        return tenant

    def ids(self) -> list[str]:
        return sorted(self._tenants.keys())
