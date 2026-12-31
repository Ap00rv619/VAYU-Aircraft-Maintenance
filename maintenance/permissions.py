from rest_framework.permissions import BasePermission


class IsSuperUser(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if not hasattr(request.user, 'user_role'):
            return False

        return request.user.user_role.name == 'SUPERUSER'


class IsAdmin(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if not hasattr(request.user, 'user_role'):
            return False

        return request.user.user_role.name == 'ADMIN'

class IsTechnician(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if not hasattr(request.user, 'user_role'):
            return False

        return request.user.user_role.name == 'TECHNICIAN'

class IsAdminOrSuperUser(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if not hasattr(request.user, 'user_role'):
            return False

        return request.user.user_role.name in ['ADMIN', 'SUPERUSER']


# MaintenanceRecordPermission class to handle permissions for MaintenanceRecordViewSet
class MaintenanceRecordPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if not hasattr(request.user, 'user_role'):
            return False

        role = request.user.user_role.name

        # SUPERUSER and ADMIN can perform all operations
        if role in ['SUPERUSER', 'ADMIN']:
            return True

        # TECHNICIAN can view and update records
        if role == 'TECHNICIAN':

            if request.method in ['GET', 'PUT', 'PATCH']:
                return True

            return False

        return False

# PartPermission class to handle permissions for PartViewSet
class PartPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if not hasattr(request.user, 'user_role'):
            return False

        role = request.user.user_role.name

        if role in ['SUPERUSER', 'ADMIN']:
            return True

        if role == 'TECHNICIAN':

            if request.method in ['GET', 'HEAD', 'OPTIONS']:
                return True

            return False

        return False




# Permission class for managing fitted parts.
class PartsUsagePermission(BasePermission):

    def has_permission(self, request, view):

        # User must be authenticated.
        if not request.user.is_authenticated:
            return False

        if not hasattr(request.user, 'user_role'):
            return False

        role = request.user.user_role.name

        # All authorised roles can view fitted parts.
        if request.method in ['GET', 'HEAD', 'OPTIONS']:
            return role in ['SUPERUSER', 'ADMIN', 'TECHNICIAN']

        # Only Admin, Superuser and Technicians can attempt modifications.
        if request.method in ['POST', 'DELETE']:
            return role in ['SUPERUSER', 'ADMIN', 'TECHNICIAN']

        return False

    def has_object_permission(self, request, view, obj):

        role = request.user.user_role.name

        # All authorised roles can view fitted parts.
        if request.method in ['GET', 'HEAD', 'OPTIONS']:
            return True

        # Parts cannot be modified after sign-off or closure.
        if obj.status not in ['OPEN', 'IN_PROGRESS']:
            return False

        # Admin and Superuser can manage fitted parts.
        if role in ['SUPERUSER', 'ADMIN']:
            return True

        # Technician can manage parts only on their assigned record.
        if role == 'TECHNICIAN':
            return (
                obj.responsible_technician.user_id
                == request.user.id
            )

        return False