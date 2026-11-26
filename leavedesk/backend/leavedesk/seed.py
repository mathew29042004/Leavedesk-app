from sqlalchemy import select
from sqlalchemy.orm import Session

from leavedesk.api.security import hash_password
from leavedesk.db import models as db
from leavedesk.domain.policies import all_policies

# name, department, is manager, name of the manager
DEMO_PEOPLE = [
    ("Latha Menon", "Engineering", True, None),
    ("Arun Pillai", "Finance", True, None),
    ("Divya Nair", "Engineering", False, "Latha Menon"),
    ("Joel Mathew", "Engineering", False, "Latha Menon"),
    ("Farah Khan", "Finance", False, "Arun Pillai"),
]


def seed_demo(session: Session, tenant_name: str, password: str) -> None:
    if session.scalar(select(db.Tenant).where(db.Tenant.name == tenant_name)):
        return
    tenant = db.Tenant(name=tenant_name)
    session.add(tenant)
    session.flush()
    add_leave_types(session, tenant.id)
    add_people(session, tenant.id, password)


def add_leave_types(session: Session, tenant_id: int) -> None:
    for policy in all_policies().values():
        leave_type = db.LeaveType(
            tenant_id=tenant_id,
            code=policy.leave_type.value,
            days_per_year=policy.days_per_year,
        )
        session.add(leave_type)


def add_people(session: Session, tenant_id: int, password: str) -> None:
    departments = {}
    for name in ("Engineering", "Finance"):
        departments[name] = db.Department(tenant_id=tenant_id, name=name)
        session.add(departments[name])
    session.flush()

    ids = {None: None}  # a manager has no manager
    for name, department, is_manager, manager in DEMO_PEOPLE:
        email = name.split()[0].lower() + "@example.com"
        employee = db.Employee(
            tenant_id=tenant_id,
            department_id=departments[department].id,
            manager_id=ids[manager],
            name=name,
            email=email,
            is_manager=is_manager,
        )
        session.add(employee)
        session.flush()
        ids[name] = employee.id
        user = db.User(
            tenant_id=tenant_id,
            employee_id=employee.id,
            email=email,
            password_hash=hash_password(password),
        )
        session.add(user)


def find_tenant_id(session: Session, tenant_name: str) -> int:
    return session.scalars(select(db.Tenant.id).where(db.Tenant.name == tenant_name)).one()
