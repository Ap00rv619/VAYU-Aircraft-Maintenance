
from urllib import request

from django.db.migrations import serializer
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from django.utils import timezone
from datetime import timedelta

from .models import MaintenanceRecord
from .serializers import MaintenanceRecordSerializer

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from .serializers import UserCreateSerializer
from .permissions import (
    IsAdminOrSuperUser,
    IsTechnician,
    MaintenanceRecordPermission,
    PartPermission,
    PartsUsagePermission,
)

from django.contrib.auth import get_user_model
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from .permissions import IsSuperUser

from .models import Part
from .serializers import PartSerializer
from .models import PartsUsed
from .serializers import PartsUsedSerializer
from .permissions import PartsUsagePermission
from django.db.models.deletion import ProtectedError
from rest_framework.exceptions import ValidationError
from .models import AuditLog
from .serializers import AuditLogSerializer
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from .filters import MaintenanceRecordFilter
import csv
from django.http import HttpResponse

from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
from django.db import connection, transaction

from rest_framework.generics import ListAPIView

from .models import Category, Technician

from .serializers import (
    CategorySerializer,
    TechnicianSerializer
)
from .serializers import AdminUserSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated


# Audit Log function
def create_audit_log(user, action, entity, record_id, details=None):

    AuditLog.objects.create(
        user=user,
        action=action,
        entity=entity,
        record_id=record_id,
        details=details or {}
    )


# Rule 3 : Function to identify overdue maintenance records
def get_overdue_records():

    seven_days_ago = timezone.now() - timedelta(days=7)

    overdue_records = MaintenanceRecord.objects.filter(
        status='OPEN',
        date_logged__lt=seven_days_ago
    )

    return overdue_records


# Maintenance Record ViewSet

class MaintenanceRecordViewSet(viewsets.ModelViewSet):

    queryset = MaintenanceRecord.objects.all()
    serializer_class = MaintenanceRecordSerializer
    filterset_class = MaintenanceRecordFilter
    search_fields = ['aircraft_serial_no']
    ordering_fields = [
        'date_logged',
        'date_resolved',
        'status',
        'aircraft_serial_no'
    ]
    ordering = ['-date_logged']

    permission_classes = [MaintenanceRecordPermission]

    # Restrict technicians to their assigned maintenance records.
    def get_queryset(self):

        queryset = super().get_queryset()
        user = self.request.user

        # Administrators and Superusers can access all records.
        if (
            hasattr(user, 'user_role')
            and user.user_role.name in ['SUPERUSER', 'ADMIN']
        ):
            return queryset

        # Technicians can access only their assigned records.
        if (
            hasattr(user, 'user_role')
            and user.user_role.name == 'TECHNICIAN'
        ):
            return queryset.filter(
                responsible_technician__user=user
            )

        return queryset.none()

    # Create an audit entry after a maintenance record is created.
    def perform_create(self, serializer):

        record = serializer.save()

        create_audit_log(
            user=self.request.user,
            action='CREATE',
            entity='MaintenanceRecord',
            record_id=record.id,
            details={
                'aircraft_serial_no': record.aircraft_serial_no,
                'status': record.status
            }
        )

    # Create an audit entry after a maintenance record is updated.
    def perform_update(self, serializer):

        record = serializer.save()

        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            entity='MaintenanceRecord',
            record_id=record.id,
            details={
                'aircraft_serial_no': record.aircraft_serial_no,
                'status': record.status
            }
        )

    # Delete the record and create its audit entry in one transaction.
    def perform_destroy(self, instance):

        record_id = instance.id

        details = {
            'aircraft_serial_no': instance.aircraft_serial_no,
            'status': instance.status
        }

        with transaction.atomic():

            instance.delete()

            create_audit_log(
                user=self.request.user,
                action='DELETE',
                entity='MaintenanceRecord',
                record_id=record_id,
                details=details
            )

    # Return overdue records visible to the current user.
    @action(detail=False, methods=['get'])
    def overdue(self, request):

        records = self.get_queryset().filter(
            status='OPEN',
            date_logged__lt=timezone.now() - timedelta(days=7)
        )

        serializer = self.get_serializer(records, many=True)

        return Response(serializer.data)

    # --------------------------------------------------
    # TECHNICIAN SIGN-OFF
    # --------------------------------------------------

    # Assigned technician submits completed repair for approval.
    @action(
        detail=True,
        methods=['post'],
        url_path='technician-signoff',
        permission_classes=[IsTechnician]
    )
    def technician_signoff(self, request, pk=None):

        maintenance_record = self.get_object()

        # Verify that the logged-in technician is assigned to this record.
        if maintenance_record.responsible_technician.user_id != request.user.id:

            return Response(
                {
                    'error': 'Only the assigned technician can sign off this repair.'
                },
                status=status.HTTP_403_FORBIDDEN
            )

        # Sign-off is allowed only while the repair is in progress.
        if maintenance_record.status != 'IN_PROGRESS':

            return Response(
                {
                    'error': 'Only IN_PROGRESS records can be submitted for approval.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # At least one fitted part must be recorded.
        if not maintenance_record.part_entries.exists():

            return Response(
                {
                    'error': 'Record at least one fitted part before signing off.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        notes = request.data.get('notes', '')

        if not isinstance(notes, str):

            return Response(
                {'error': 'Sign-off notes must be text.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            maintenance_record.technician_signed_off_by = (
                maintenance_record.responsible_technician
            )

            maintenance_record.technician_signed_off_at = timezone.now()

            maintenance_record.technician_signoff_notes = notes.strip()

            maintenance_record.status = 'PENDING_APPROVAL'

            maintenance_record.save()

            create_audit_log(
                user=request.user,
                action='TECHNICIAN_SIGN_OFF',
                entity='MaintenanceRecord',
                record_id=maintenance_record.id,
                details={
                    'aircraft_serial_no': maintenance_record.aircraft_serial_no,
                    'notes': notes.strip()
                }
            )

        return Response(
            {
                'message': 'Repair submitted for administrator approval.',
                'status': maintenance_record.status
            },
            status=status.HTTP_200_OK
        )

    # --------------------------------------------------
    # ADMINISTRATOR APPROVAL
    # --------------------------------------------------

    # Administrator or Superuser approves the technician's sign-off.
    @action(
        detail=True,
        methods=['post'],
        url_path='approve-closure',
        permission_classes=[IsAdminOrSuperUser]
    )
    def approve_closure(self, request, pk=None):

        maintenance_record = self.get_object()

        # Only records awaiting approval can be approved.
        if maintenance_record.status != 'PENDING_APPROVAL':

            return Response(
                {
                    'error': 'Only records pending approval can be approved.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Verify technician sign-off exists.
        if not maintenance_record.technician_signed_off_at:

            return Response(
                {
                    'error': 'Technician sign-off is missing.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Verify fitted parts exist.
        if not maintenance_record.part_entries.exists():

            return Response(
                {
                    'error': 'No fitted parts are recorded for this repair.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        review_comments = request.data.get('review_comments', '')

        if not isinstance(review_comments, str):

            return Response(
                {'error': 'Review comments must be text.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            maintenance_record.reviewed_by = request.user

            maintenance_record.reviewed_at = timezone.now()

            maintenance_record.review_comments = review_comments.strip()

            # Resolution date is recorded only after approval.
            maintenance_record.date_resolved = timezone.now()

            maintenance_record.status = 'CLOSED'

            maintenance_record.save()

            create_audit_log(
                user=request.user,
                action='APPROVE_CLOSURE',
                entity='MaintenanceRecord',
                record_id=maintenance_record.id,
                details={
                    'aircraft_serial_no': maintenance_record.aircraft_serial_no,
                    'review_comments': review_comments.strip()
                }
            )

        return Response(
            {
                'message': 'Repair approved. Maintenance record closed successfully.',
                'status': maintenance_record.status,
                'date_resolved': maintenance_record.date_resolved
            },
            status=status.HTTP_200_OK
        )

    # --------------------------------------------------
    # ADMINISTRATOR REJECTION
    # --------------------------------------------------

    # Administrator rejects repair and returns it to the technician.
    @action(
        detail=True,
        methods=['post'],
        url_path='reject-closure',
        permission_classes=[IsAdminOrSuperUser]
    )
    def reject_closure(self, request, pk=None):

        maintenance_record = self.get_object()

        # Only records awaiting approval can be rejected.
        if maintenance_record.status != 'PENDING_APPROVAL':

            return Response(
                {
                    'error': 'Only records pending approval can be rejected.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        review_comments = request.data.get('review_comments', '')

        if not isinstance(review_comments, str):

            return Response(
                {'error': 'Review comments must be text.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Rejection reason is compulsory.
        if not review_comments.strip():

            return Response(
                {
                    'error': 'Review comments are mandatory when rejecting a repair.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            maintenance_record.reviewed_by = request.user

            maintenance_record.reviewed_at = timezone.now()

            maintenance_record.review_comments = review_comments.strip()

            # Return the record for additional repair work.
            maintenance_record.status = 'IN_PROGRESS'

            # Clear the old sign-off.
            # Technician must sign off again after further repair.
            maintenance_record.technician_signed_off_by = None

            maintenance_record.technician_signed_off_at = None

            maintenance_record.technician_signoff_notes = ''

            maintenance_record.date_resolved = None

            maintenance_record.save()

            create_audit_log(
                user=request.user,
                action='REJECT_CLOSURE',
                entity='MaintenanceRecord',
                record_id=maintenance_record.id,
                details={
                    'aircraft_serial_no': maintenance_record.aircraft_serial_no,
                    'review_comments': review_comments.strip()
                }
            )

        return Response(
            {
                'message': 'Repair rejected. Record returned to IN_PROGRESS.',
                'status': maintenance_record.status,
                'review_comments': maintenance_record.review_comments
            },
            status=status.HTTP_200_OK
        )

    # --------------------------------------------------
    # PARTS USAGE
    # --------------------------------------------------

    # Retrieve or add spare parts for a maintenance record.
    @action(
        detail=True,
        methods=['get', 'post'],
        url_path='parts',
        permission_classes=[PartsUsagePermission]
    )
    def parts(self, request, pk=None):

        maintenance_record = self.get_object()

        # Retrieve parts already used in this maintenance record.
        if request.method == 'GET':

            parts_used = maintenance_record.part_entries.all()

            serializer = PartsUsedSerializer(
                parts_used,
                many=True
            )

            return Response(serializer.data)

        # Add a spare part to this maintenance record.
        if request.method == 'POST':

            serializer = PartsUsedSerializer(
                data=request.data,
                context={
                    'maintenance_record': maintenance_record
                }
            )

            serializer.is_valid(raise_exception=True)

            with transaction.atomic():

                parts_used = serializer.save(
                    maintenance_record=maintenance_record
                )

                create_audit_log(
                    user=request.user,
                    action='ADD_PART',
                    entity='MaintenanceRecord',
                    record_id=maintenance_record.id,
                    details={
                        'part_id': parts_used.part.id,
                        'quantity': parts_used.quantity
                    }
                )

            return Response(
                serializer.data,
                status=status.HTTP_201_CREATED
            )

    # Remove a part usage entry from a maintenance record.
    @action(
        detail=True,
        methods=['delete'],
        url_path=r'parts/(?P<parts_used_id>[^/.]+)',
        permission_classes=[PartsUsagePermission]
    )
    def remove_part(self, request, pk=None, parts_used_id=None):

        maintenance_record = self.get_object()

        # Find the usage entry belonging to this maintenance record.
        try:

            parts_used = PartsUsed.objects.get(
                id=parts_used_id,
                maintenance_record=maintenance_record
            )

        except PartsUsed.DoesNotExist:

            return Response(
                {'error': 'Part usage entry not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Save details before deleting the usage entry.
        details = {
            'part_id': parts_used.part.id,
            'part_number': parts_used.part.part_number,
            'quantity': parts_used.quantity,
            'parts_used_id': parts_used.id
        }

        with transaction.atomic():

            parts_used.delete()

            create_audit_log(
                user=request.user,
                action='REMOVE_PART',
                entity='MaintenanceRecord',
                record_id=maintenance_record.id,
                details=details
            )

        return Response(
            {
                'message': 'Part removed from maintenance record.'
            },
            status=status.HTTP_200_OK
        )



# User Creation API
class UserCreateAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]

    def post(self, request):

        serializer = UserCreateSerializer(
            data=request.data,
            context={'request': request}
        )

        if serializer.is_valid():

            user = serializer.save()

            create_audit_log(
                user=request.user,
                action='CREATE',
                entity='User',
                record_id=user.id,
                details={
                    'username': user.username,
                    'role': user.user_role.name
                }
            )

            return Response({
                'message': 'User created successfully.',
                'username': user.username,
                'role': user.user_role.name
            }, status=status.HTTP_201_CREATED)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

# Creating the revoke ADMIN API
User = get_user_model()


class RevokeAdminAPIView(APIView):

    permission_classes = [IsAuthenticated, IsSuperUser]

    def post(self, request, user_id):

        try:
            user = User.objects.get(id=user_id)

        except User.DoesNotExist:
            return Response(
                {'error': 'User not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        if not hasattr(user, 'user_role'):
            return Response(
                {'error': 'User does not have an assigned role.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if user.user_role.name != 'ADMIN':
            return Response(
                {'error': 'Only ADMIN accounts can be revoked.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        user.is_active = False
        user.save()
        create_audit_log(
            user=request.user,
            action='REVOKE_ADMIN',
            entity='User',
            record_id=user.id,
            details={
                'username': user.username,
                'role': user.user_role.name
            }
        )

        return Response(
            {'message': 'ADMIN account deactivated successfully.'},
            status=status.HTTP_200_OK
        )

# Reactiate the ADMIN API
class ReactivateAdminAPIView(APIView):

    permission_classes = [IsAuthenticated, IsSuperUser]

    def post(self, request, user_id):

        try:
            user = User.objects.get(id=user_id)

        except User.DoesNotExist:
            return Response(
                {'error': 'User not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        if not hasattr(user, 'user_role'):
            return Response(
                {'error': 'User does not have an assigned role.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if user.user_role.name != 'ADMIN':
            return Response(
                {'error': 'Only ADMIN accounts can be reactivated.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if user.is_active:
            return Response(
                {'message': 'ADMIN account is already active.'},
                status=status.HTTP_200_OK
            )

        user.is_active = True
        user.save()
        create_audit_log(
            user=request.user,
            action='REACTIVATE_ADMIN',
            entity='User',
            record_id=user.id,
            details={
                'username': user.username,
                'role': user.user_role.name
            }
        )

        return Response(
            {'message': 'ADMIN account reactivated successfully.'},
            status=status.HTTP_200_OK
        )


# API to retrieve all ADMIN accounts.
# Only SUPERUSER can access this endpoint.
class AdminListAPIView(ListAPIView):

    serializer_class = AdminUserSerializer

    permission_classes = [IsAuthenticated, IsSuperUser]

    queryset = User.objects.filter(
        user_role__name='ADMIN'
    ).select_related(
        'user_role'
    ).order_by('username')


class PartViewSet(viewsets.ModelViewSet):

    queryset = Part.objects.all()

    serializer_class = PartSerializer
    permission_classes = [PartPermission]

    # Audit log for parts. Superuser and admin only can cretae parts.
    def perform_create(self, serializer):

        part = serializer.save()

        create_audit_log(
            user=self.request.user,
            action='CREATE',
            entity='Part',
            record_id=part.id,
            details={
                'part_number': part.part_number,
                'name': part.name
            }
        )

    # Audit log for parts when update request is sent.
    def perform_update(self, serializer):

        part = serializer.save()

        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            entity='Part',
            record_id=part.id,
            details={
                'part_number': part.part_number,
                'name': part.name
            }
        )


    # Override the perform_destroy method to handle ProtectedError
    # Delete a part and create an audit entry only after successful deletion.
    def perform_destroy(self, instance):

        part_id = instance.id

        details = {
            'part_number': instance.part_number,
            'name': instance.name
        }

        try:

            with transaction.atomic():

                instance.delete()

                create_audit_log(
                    user=self.request.user,
                    action='DELETE',
                    entity='Part',
                    record_id=part_id,
                    details=details
                )

        except ProtectedError:

            raise ValidationError(
                "Cannot delete this part because it has already "
                "been used in maintenance records."
            )

# Create audit log API
class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):

    queryset = AuditLog.objects.all().order_by('-timestamp')
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminOrSuperUser]

# Dashboard API view

# Dashboard API view
class DashboardSummaryAPIView(APIView):

    # All authenticated users can access their dashboard summary.
    # Records are filtered according to the user's role.
    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        # Start with all maintenance records.
        records = MaintenanceRecord.objects.all()

        # Identify the logged-in user's role.
        if not hasattr(user, 'user_role'):

            return Response(
                {'error': 'User role is not assigned.'},
                status=status.HTTP_403_FORBIDDEN
            )

        role = user.user_role.name

        # ADMIN and SUPERUSER can see all maintenance records.
        if role in ['SUPERUSER', 'ADMIN']:

            pass

        # TECHNICIAN can see only records assigned to them.
        elif role == 'TECHNICIAN':

            records = records.filter(
                responsible_technician__user=user
            )

        # Reject any unexpected role.
        else:

            return Response(
                {'error': 'You do not have permission to access this dashboard.'},
                status=status.HTTP_403_FORBIDDEN
            )

        # Calculate dashboard statistics using the filtered records.
        total_records = records.count()

        open_records = records.filter(
            status='OPEN'
        ).count()

        in_progress_records = records.filter(
            status='IN_PROGRESS'
        ).count()

        pending_approval_records = records.filter(
            status='PENDING_APPROVAL'
        ).count()

        closed_records = records.filter(
            status='CLOSED'
        ).count()

        return Response({

            'total_records': total_records,

            'open_records': open_records,

            'in_progress_records': in_progress_records,

            'pending_approval_records': pending_approval_records,

            'closed_records': closed_records

        }, status=status.HTTP_200_OK)


# API view to display aircraftwise open, closed, in progress records.
class AircraftStatisticsAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]
    def get(self, request):
        aircraft_statistics = MaintenanceRecord.objects.values('aircraft_serial_no').annotate(
            total_records=Count('id'),
            open_records=Count('id', filter=Q(status='OPEN')),
            in_progress_records=Count('id', filter=Q(status='IN_PROGRESS')),
            closed_records=Count('id', filter=Q(status='CLOSED'))
        ).order_by('aircraft_serial_no')

        return Response(aircraft_statistics,status=status.HTTP_200_OK)

# API view to display category wise records.
class CategoryStatisticsAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]
    def get(self, request):
        category_statistics = MaintenanceRecord.objects.values('category__name').annotate(
            total_records=Count('id'),
            open_records=Count('id', filter=Q(status='OPEN')),
            in_progress_records=Count('id', filter=Q(status='IN_PROGRESS')),
            closed_records=Count('id', filter=Q(status='CLOSED'))
        ).order_by('category__name')
# __ The double underscore tells Django to follow the foreign-key relationship from MaintenanceRecord to Category and retrieve its name
        return Response(category_statistics,status=status.HTTP_200_OK)

# API view to fetch overdue records.
class OverdueStatisticsAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]
    def get(self, request):
        overdue_records = get_overdue_records()
        return Response({'total_overdue_records': overdue_records.count()}, status=status.HTTP_200_OK)    

# Spare Parts Statisctics Api View
class SparePartsStatisticsAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]
    def get(self, request):
        total_parts = Part.objects.count()
        total_usage_entries = PartsUsed.objects.count()
        total_quantity_used = PartsUsed.objects.aggregate(total=Sum('quantity'))['total'] or 0

        return Response({
            'total_parts_in_catalogue': total_parts,
            'total_usage_entries': total_usage_entries,
            'total_quantity_used': total_quantity_used
        }, status=status.HTTP_200_OK)

# Monthly Maintenance Statistics API
class MonthlyMaintenanceStatisticsAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]
    def get(self, request):
        monthly_data = MaintenanceRecord.objects.annotate(month=TruncMonth('date_logged')).values('month').annotate(
            total_records=Count('id'),
            open_records=Count('id', filter=Q(status='OPEN')),
            in_progress_records=Count('id', filter=Q(status='IN_PROGRESS')),
            closed_records=Count('id', filter=Q(status='CLOSED'))
        ).order_by('month')

        return Response(monthly_data, status=status.HTTP_200_OK)

# Monthly CSV Report API
class MonthlyMaintenanceCSVReportAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]
    def get(self, request):
        month = request.query_params.get('month')
        year = request.query_params.get('year')

        if not month or not year:
            return Response(
                {'error': 'Please provide both month and year.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            month = int(month)
            year = int(year)

            if month < 1 or month > 12 or year < 1:
                raise ValueError

        except ValueError:
            return Response(
                {'error': 'Please provide a valid month (1-12) and year.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        records = MaintenanceRecord.objects.filter(
            date_logged__month=month,
            date_logged__year=year
        ).select_related(
            'category',
            'responsible_technician'
        ).order_by('date_logged')

        response = HttpResponse(content_type='text/csv')

        response['Content-Disposition'] = (
            f'attachment; filename="maintenance_report_{year}_{month}.csv"'
        )

        writer = csv.writer(response)

        writer.writerow([
            'Aircraft Serial Number',
            'Category',
            'Defect Description',
            'Date Logged',
            'Date Resolved',
            'Status',
            'Responsible Technician'
        ])

        for record in records:

            writer.writerow([
                record.aircraft_serial_no,
                record.category.name,
                record.defect_description,
                record.date_logged,
                record.date_resolved or '',
                record.status,
                record.responsible_technician.full_name
                if record.responsible_technician else ''
            ])

        return response


# PDF report API
class MonthlyMaintenancePDFReportAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]
    def get(self, request):

        month = request.query_params.get('month')
        year = request.query_params.get('year')

        if not month or not year:
            return Response(
                {'error': 'Please provide both month and year.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            month = int(month)
            year = int(year)

            if month < 1 or month > 12 or year < 1:
                raise ValueError

        except ValueError:
            return Response(
                {'error': 'Please provide a valid month (1-12) and year.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        records = MaintenanceRecord.objects.filter(
            date_logged__month=month,
            date_logged__year=year
        ).select_related(
            'category',
            'responsible_technician'
        ).order_by('date_logged')

        summary = records.aggregate(
            total_records=Count('id'),
            open_records=Count('id', filter=Q(status='OPEN')),
            in_progress_records=Count('id', filter=Q(status='IN_PROGRESS')),
            closed_records=Count('id', filter=Q(status='CLOSED'))
        )

        buffer = BytesIO()

        document = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A4),
            rightMargin=30,
            leftMargin=30,
            topMargin=30,
            bottomMargin=30
        )

        styles = getSampleStyleSheet()

        elements = []

        elements.append(
            Paragraph(
                f"Monthly Aircraft Maintenance Report - {month}/{year}",
                styles['Title']
            )
        )

        elements.append(Spacer(1, 20))

        elements.append(
            Paragraph(
                f"Total Records: {summary['total_records']}",
                styles['Normal']
            )
        )

        elements.append(
            Paragraph(
                f"OPEN: {summary['open_records']} | "
                f"IN_PROGRESS: {summary['in_progress_records']} | "
                f"CLOSED: {summary['closed_records']}",
                styles['Normal']
            )
        )

        elements.append(Spacer(1, 20))

        data = [[
            'Aircraft',
            'Category',
            'Defect Description',
            'Date Logged',
            'Date Resolved',
            'Status',
            'Technician'
        ]]

        for record in records:

            data.append([
                record.aircraft_serial_no,
                record.category.name,
                Paragraph(
                    record.defect_description,
                    styles['Normal']
                ),
                record.date_logged.strftime('%d-%m-%Y'),
                record.date_resolved.strftime('%d-%m-%Y')
                if record.date_resolved else '-',
                record.status,
                record.responsible_technician.full_name
                if record.responsible_technician else '-'
            ])

        table = Table(
            data,
            repeatRows=1,
            colWidths=[75, 75, 190, 75, 75, 75, 100]
        )

        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))

        elements.append(table)

        document.build(elements)

        buffer.seek(0)

        response = HttpResponse(
            buffer.getvalue(),
            content_type='application/pdf'
        )

        response['Content-Disposition'] = (
            f'attachment; filename="maintenance_report_{year}_{month}.pdf"'
        )

        return response

# API to monitor PostgreSQL master-replica replication status.
class ReplicationStatusAPIView(APIView):

    # Only authenticated administrators can monitor replication.
    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]

    def get(self, request):

        # Execute query on the primary PostgreSQL server.
        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT
                    application_name,
                    client_addr,
                    state,
                    sync_state,
                    write_lag,
                    flush_lag,
                    replay_lag
                FROM pg_stat_replication;
            """)

            row = cursor.fetchone()

        # If no replica is connected.
        if row is None:
            return Response({
                'connected': False,
                'message': 'No replica is currently connected.'
            })

        # Prepare replication status response.
        return Response({
            'connected': True,
            'application_name': row[0],
            'client_address': str(row[1]),
            'state': row[2],
            'sync_mode': row[3],
            'write_lag': str(row[4]) if row[4] is not None else None,
            'flush_lag': str(row[5]) if row[5] is not None else None,
            'replay_lag': str(row[6]) if row[6] is not None else None,
        })


# API to retrieve available maintenance categories.
class CategoryListAPIView(ListAPIView):

    queryset = Category.objects.all().order_by('name')
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]


# API to retrieve available technicians.
class TechnicianListAPIView(ListAPIView):

    queryset = Technician.objects.select_related('user').all().order_by('employee_id')
    serializer_class = TechnicianSerializer
    permission_classes = [IsAuthenticated]

# API to retrieve details of the currently logged-in user.
class CurrentUserAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        role = None

        if hasattr(request.user, 'user_role'):
            role = request.user.user_role.name

        return Response({
            'id': request.user.id,
            'username': request.user.username,
            'email': request.user.email,
            'role': role,
            'is_active': request.user.is_active
        })


# API to deactivate a TECHNICIAN account.
# Both SUPERUSER and ADMIN can deactivate technicians.
class DeactivateTechnicianAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]

    def post(self, request, user_id):

        # Find the technician's login account.
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Prevent users from deactivating their own account.
        if user.id == request.user.id:
            return Response(
                {'error': 'You cannot deactivate your own account.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Verify that the target account has an assigned role.
        if not hasattr(user, 'user_role'):
            return Response(
                {'error': 'User does not have an assigned role.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Only technician accounts can be deactivated through this API.
        if user.user_role.name != 'TECHNICIAN':
            return Response(
                {'error': 'This action is only allowed for technician accounts.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check whether the account is already inactive.
        if not user.is_active:
            return Response(
                {'message': 'Technician account is already deactivated.'},
                status=status.HTTP_200_OK
            )

        # Deactivate the technician's login account.
        user.is_active = False
        user.save(update_fields=['is_active'])

        # Record the deactivation in the audit log.
        create_audit_log(
            user=request.user,
            action='DEACTIVATE_TECHNICIAN',
            entity='User',
            record_id=user.id,
            details={
                'username': user.username,
                'role': user.user_role.name
            }
        )

        return Response({
            'message': 'Technician account deactivated successfully.'
        })


# API to reactivate a previously deactivated TECHNICIAN account.
# Both SUPERUSER and ADMIN can reactivate technicians.
class ReactivateTechnicianAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminOrSuperUser]

    def post(self, request, user_id):

        # Find the technician's login account.
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Verify that the target account has an assigned role.
        if not hasattr(user, 'user_role'):
            return Response(
                {'error': 'User does not have an assigned role.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Only technician accounts can be reactivated through this API.
        if user.user_role.name != 'TECHNICIAN':
            return Response(
                {'error': 'This action is only allowed for technician accounts.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check whether the account is already active.
        if user.is_active:
            return Response(
                {'message': 'Technician account is already active.'},
                status=status.HTTP_200_OK
            )

        # Reactivate the technician's login account.
        user.is_active = True
        user.save(update_fields=['is_active'])

        # Record the reactivation in the audit log.
        create_audit_log(
            user=request.user,
            action='REACTIVATE_TECHNICIAN',
            entity='User',
            record_id=user.id,
            details={
                'username': user.username,
                'role': user.user_role.name
            }
        )

        return Response({
            'message': 'Technician account reactivated successfully.'
        })
