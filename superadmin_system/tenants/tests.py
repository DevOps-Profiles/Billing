from django.test import TestCase
from django.contrib.auth.models import User
from .models import Branch, BranchAdminAccount

class BranchAdminAccountTest(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(name="Test Branch", status="active")
        self.user = User.objects.create_user(username="testadmin", password="password123")

    def test_branch_admin_creation(self):
        """Test that a BranchAdminAccount can be created and linked."""
        admin_account = BranchAdminAccount.objects.create(
            user=self.user,
            branch=self.branch
        )
        self.assertEqual(admin_account.user.username, "testadmin")
        self.assertEqual(admin_account.branch.name, "Test Branch")
        self.assertEqual(self.branch.admins.count(), 1)
        self.assertEqual(self.user.branch_admin, admin_account)
