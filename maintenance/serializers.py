
from rest_framework import serializers
from .models import (
    MaintenanceRecord,
    Role,
    Part,
    PartsUsed,
    AuditLog,
    Technician,
    Category
)
from django.contrib.auth import get_user_model
from django.db import transaction
from django.contrib.auth.password_validation import validate_password


User = get_user_model()

class MaintenanceRecordSerializer(serializers.ModelSerializer):

    class Meta:
        model = MaintenanceRecord
        fields = '__all__'

        # Workflow fields remain protected.
        # Status is writable only for the specific transition
        # validated below.
        read_only_fields = [
            'date_logged',
            'created_at',
            'updated_at',
            'date_resolved',
            'technician_signed_off_by',
            'technician_signed_off_at',
            'technician_signoff_notes',
            'reviewed_by',
            'reviewed_at',
            'review_comments',
        ]

    def validate(self, attrs):

        request = self.context.get('request')

        # Prevent users from bypassing the approval workflow.
        protected_fields = [
            'date_resolved',
            'technician_signed_off_by',
            'technician_signed_off_at',
            'technician_signoff_notes',
            'reviewed_by',
            'reviewed_at',
            'review_comments',
        ]

        if request and request.method in ['POST', 'PUT', 'PATCH']:

            attempted_fields = [
                field for field in protected_fields
                if field in request.data
            ]

            if attempted_fields:
                raise serializers.ValidationError({
                    field:
                    'This field can only be changed through the maintenance approval workflow API.'
                    for field in attempted_fields
                })

        # Validate OPEN to IN_PROGRESS transition.
        if 'status' in attrs:

            # Status cannot be manually assigned during creation.
            if self.instance is None:
                raise serializers.ValidationError({
                    'status':
                    'New maintenance records must start with OPEN status.'
                })

            requested_status = attrs['status']

            # Only OPEN to IN_PROGRESS is permitted manually.
            if not (
                self.instance.status == 'OPEN'
                and requested_status == 'IN_PROGRESS'
            ):
                raise serializers.ValidationError({
                    'status':
                    'Only the transition from OPEN to IN_PROGRESS is allowed.'
                })

            # Identify the requesting user's role.
            user = request.user if request else None

            if (
                user is None
                or not user.is_authenticated
                or not hasattr(user, 'user_role')
            ):
                raise serializers.ValidationError({
                    'status': 'You are not authorised to change this status.'
                })

            role = user.user_role.name

            # Admin and Superuser can start the repair.
            if role in ['SUPERUSER', 'ADMIN']:
                pass

            # Only the assigned technician can start the repair.
            elif role == 'TECHNICIAN':

                if self.instance.responsible_technician.user_id != user.id:
                    raise serializers.ValidationError({
                        'status':
                        'Only the assigned technician can start this repair.'
                    })

            else:
                raise serializers.ValidationError({
                    'status': 'You are not authorised to change this status.'
                })

        # Technicians cannot change the responsible technician.
        if (
            self.instance is not None
            and request is not None
            and request.user.is_authenticated
            and hasattr(request.user, 'user_role')
            and request.user.user_role.name == 'TECHNICIAN'
        ):

            requested_technician = attrs.get(
                'responsible_technician',
                self.instance.responsible_technician
            )

            if requested_technician != self.instance.responsible_technician:
                raise serializers.ValidationError({
                    'responsible_technician':
                    'Technicians cannot change the responsible technician.'
                })

        # Technician assignment is mandatory.
        responsible_technician = attrs.get(
            'responsible_technician',
            self.instance.responsible_technician if self.instance else None
        )

        if responsible_technician is None:
            raise serializers.ValidationError({
                'responsible_technician':
                'A technician must be assigned before creating a maintenance record.'
            })

        aircraft_serial_no = attrs.get(
            'aircraft_serial_no',
            self.instance.aircraft_serial_no if self.instance else None
        )

        # Maximum 3 active records per aircraft.
        active_statuses = [
            'OPEN',
            'IN_PROGRESS',
            'PENDING_APPROVAL'
        ]

        if self.instance is None or self.instance.status in active_statuses:

            records = MaintenanceRecord.objects.filter(
                aircraft_serial_no=aircraft_serial_no,
                status__in=active_statuses
            )

            if self.instance:
                records = records.exclude(id=self.instance.id)

            if records.count() >= 3:
                raise serializers.ValidationError({
                    'error':
                    'Maximum 3 active maintenance records allowed per aircraft.'
                })

        # Prevent modifications to records awaiting approval.
        if (
            self.instance is not None
            and self.instance.status == 'PENDING_APPROVAL'
        ):
            raise serializers.ValidationError({
                'error':
                'This maintenance record is awaiting Administrator review.'
            })

        # Prevent modifications to closed records.
        if (
            self.instance is not None
            and self.instance.status == 'CLOSED'
        ):
            raise serializers.ValidationError({
                'error':
                'Closed maintenance records cannot be modified.'
            })

        return attrs



# Serializer for User Creation with Role Assignment.
# Superuser can create ADMIN and TECHNICIAN accounts.
# Admin can create TECHNICIAN accounts.
class UserCreateSerializer(serializers.Serializer):

    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False)
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=['ADMIN', 'TECHNICIAN'])

    # Technician profile fields
    employee_id = serializers.CharField(max_length=30, required=False)
    full_name = serializers.CharField(max_length=100, required=False)
    contact = serializers.CharField(
        max_length=15,
        required=False,
        allow_blank=False,
        allow_null=False
    )

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError(
                'A user with this username already exists.'
            )
        return value

    def validate_employee_id(self, value):
        if Technician.objects.filter(employee_id=value).exists():
            raise serializers.ValidationError(
                'A technician with this employee ID already exists.'
            )
        return value

    def validate(self, attrs):

        requesting_user = self.context['request'].user
        requesting_role = requesting_user.user_role.name

        role = attrs['role']

        # Check permissions based on the requesting user's role.
        if requesting_role == 'SUPERUSER':
            pass

        elif requesting_role == 'ADMIN':
            if role != 'TECHNICIAN':
                raise serializers.ValidationError(
                    "ADMIN can only create TECHNICIAN accounts."
                )

        else:
            raise serializers.ValidationError(
                "You do not have permission to create users."
            )

        # Technician accounts must have complete profile details.
        if role == 'TECHNICIAN':

            if not attrs.get('employee_id'):
                raise serializers.ValidationError({
                    'employee_id':
                    'Employee ID is required for technicians.'
                })

            if not attrs.get('full_name'):
                raise serializers.ValidationError({
                    'full_name':
                    'Full name is required for technicians.'
                })

            if not attrs.get('contact'):
                raise serializers.ValidationError({
                    'contact':
                    'Contact number is required for technicians.'
                })

        return attrs

    @transaction.atomic
    def create(self, validated_data):

        username = validated_data['username']
        email = validated_data.get('email', '')
        password = validated_data['password']
        role = validated_data['role']

        # Create login account.
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        # Assign application role.
        Role.objects.create(
            user=user,
            name=role
        )

        # Automatically create technician profile.
        if role == 'TECHNICIAN':

            Technician.objects.create(
                user=user,
                employee_id=validated_data['employee_id'],
                full_name=validated_data['full_name'],
                contact=validated_data['contact']
            )

        return user

# Serializer for Part Model.
class PartSerializer(serializers.ModelSerializer):

    class Meta:
        model = Part
        fields = '__all__'


# Serializer for PartsUsed Model.

# Serializer for PartsUsed Model.
class PartsUsedSerializer(serializers.ModelSerializer):

    class Meta:
        model = PartsUsed
        fields = '__all__'
        read_only_fields = ['used_at', 'maintenance_record']

    # Validate spare part usage.
    def validate(self, attrs):

        maintenance_record = self.context.get('maintenance_record')
        part = attrs.get('part')

        # Maintenance record must be provided.
        if maintenance_record is None:
            raise serializers.ValidationError({
                'maintenance_record': 'Maintenance record is required.'
            })

        # Parts can only be added while OPEN or IN_PROGRESS.
        if maintenance_record.status not in ['OPEN', 'IN_PROGRESS']:
            raise serializers.ValidationError({
                'maintenance_record':
                'Parts can only be added while the record is OPEN or IN_PROGRESS.'
            })

        # Prevent duplicate parts for the same maintenance record.
        if PartsUsed.objects.filter(
            maintenance_record=maintenance_record,
            part=part
        ).exists():
            raise serializers.ValidationError({
                'part':
                'This part has already been added to this maintenance record.'
            })

        # Quantity must be greater than zero.
        quantity = attrs.get('quantity', 1)

        if quantity <= 0:
            raise serializers.ValidationError({
                'quantity': 'Quantity must be greater than zero.'
            })

        return attrs



# Serializer for viewing audit logs.
class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source='user.username',
        read_only=True,
        allow_null=True
    )

    class Meta:
        model = AuditLog
        fields = [
            'id',
            'action',
            'entity',
            'record_id',
            'details',
            'timestamp',
            'user',
            'username'
        ]
        read_only_fields = fields

# Serializer for displaying maintenance categories.
class CategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = Category
        fields = ['id', 'name']


# Serializer for displaying technicians in dropdowns.
class TechnicianSerializer(serializers.ModelSerializer):

    user_id = serializers.IntegerField(
        source='user.id',
        read_only=True,
        allow_null=True
    )

    username = serializers.CharField(
        source='user.username',
        read_only=True,
        allow_null=True
    )

    email = serializers.EmailField(
        source='user.email',
        read_only=True,
        allow_null=True
    )

    is_active = serializers.BooleanField(
        source='user.is_active',
        read_only=True,
        allow_null=True
    )

    class Meta:
        model = Technician
        fields = [
            'id',
            'user_id',
            'employee_id',
            'full_name',
            'username',
            'email',
            'contact',
            'is_active'
        ]


# Serializer for displaying ADMIN accounts to the SUPERUSER.
class AdminUserSerializer(serializers.ModelSerializer):

    role = serializers.CharField(
        source='user_role.name',
        read_only=True
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'role',
            'is_active',
            'last_login',
            'date_joined'
        ]
