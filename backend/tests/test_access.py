from app.models import Role
def test_owner_and_manager_roles(): assert {Role.OWNER.value,Role.MANAGER.value}=={"OWNER","MANAGER"}
def test_client_role_not_staff(): assert "CLIENT" not in [r.value for r in Role]
