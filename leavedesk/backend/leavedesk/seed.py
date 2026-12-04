from sqlalchemy import select
from sqlalchemy.orm import Session

from leavedesk.api.security import hash_password
from leavedesk.db import models as db
from leavedesk.domain.policies import all_policies

# name, people who must be at work each day
DEMO_DEPARTMENTS = [
    ("Engineering", 2),
    ("Finance", 1),
    ("Human Resources", 2),
    ("Sales", 3),
]

# name, department, is manager, name of the manager
DEMO_PEOPLE = [
    ("Latha Menon", "Engineering", True, None),
    ("Arun Pillai", "Finance", True, None),
    ("Divya Nair", "Engineering", False, "Latha Menon"),
    ("Joel Mathew", "Engineering", False, "Latha Menon"),
    ("Farah Khan", "Finance", False, "Arun Pillai"),
    ("Meera Krishnan", "Human Resources", True, None),
    ("Nikhil Rao", "Human Resources", False, "Meera Krishnan"),
    ("Priya Sharma", "Human Resources", False, "Meera Krishnan"),
    ("Sana Sheikh", "Human Resources", False, "Meera Krishnan"),
    ("Vikram Singh", "Sales", True, None),
    ("Ananya Das", "Sales", False, "Vikram Singh"),
    ("Rohan Gupta", "Sales", False, "Vikram Singh"),
    ("Kavya Reddy", "Sales", False, "Vikram Singh"),
    ("Imran Ali", "Sales", False, "Vikram Singh"),
]


def seed_demo(session: Session, tenant_name: str, password: str) -> None:
    """Adds the demo company. Runs at every start, and only adds what is missing,
    so people added to this list later also reach an existing database."""
    tenant = session.scalar(select(db.Tenant).where(db.Tenant.name == tenant_name))
    if tenant is None:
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
    query = select(db.Department).where(db.Department.tenant_id == tenant_id)
    departments = {row.name: row for row in session.scalars(query)}
    for name, min_present in DEMO_DEPARTMENTS:
        if name not in departments:
            departments[name] = db.Department(
                tenant_id=tenant_id, name=name, min_present=min_present
            )
            session.add(departments[name])
    session.flush()

    query = select(db.Employee).where(db.Employee.tenant_id == tenant_id)
    ids = {row.name: row.id for row in session.scalars(query)}
    ids[None] = None  # a manager has no manager
    missing = [person for person in DEMO_PEOPLE if person[0] not in ids]
    if not missing:
        return
    # Argon2 is slow on purpose; the demo people share one password, so hash it once
    password_hash = hash_password(password)
    for name, department, is_manager, manager in missing:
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
        session.add(
            db.User(
                tenant_id=tenant_id,
                employee_id=employee.id,
                email=email,
                password_hash=password_hash,
            )
        )


def find_tenant_id(session: Session, tenant_name: str) -> int:
    return session.scalars(select(db.Tenant.id).where(db.Tenant.name == tenant_name)).one()
