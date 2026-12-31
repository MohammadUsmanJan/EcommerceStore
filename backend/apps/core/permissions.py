from rest_framework.permissions import BasePermission


class IsStaffRole(BasePermission):
    """Staff and admins may use the dashboard."""

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role in ("staff", "admin"))


class IsAdminRole(BasePermission):
    """Money-moving and configuration actions are admin only."""

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role == "admin")


class StaffReadAdminWrite(IsStaffRole):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.method in ("GET", "HEAD", "OPTIONS") or request.user.role == "admin"
