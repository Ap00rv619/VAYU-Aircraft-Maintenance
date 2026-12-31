
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from rest_framework.test import APITestCase
from rest_framework import status
from django.utils import timezone
from datetime import timedelta

from .models import (
    Role,
    Technician,
    Category,
    Part,
    MaintenanceRecord,
    PartsUsed,
    AuditLog
)

User = get_user_model()


# ============================================================
# TEST 1: ROLE-BASED ACCESS AND TECHNICIAN OWNERSHIP
# ============================================================

class MaintenanceAccessControlTests(APITestCase):

    def setUp(self):

        self.admin = User.objects.create_user(
            username='test_admin',
            password='TestPassword@123'
        )

        self.technician1_user = User.objects.create_user(
            username='test_technician1',
            password='TestPassword@123'
        )

        self.technician2_user = User.objects.create_user(
            username='test_technician2',
            password='TestPassword@123'
        )

        Role.objects.create(user=self.admin, name='ADMIN')
        Role.objects.create(user=self.technician1_user, name='TECHNICIAN')
        Role.objects.create(user=self.technician2_user, name='TECHNICIAN')

        # Technician profiles with mandatory contact numbers.
        self.technician1 = Technician.objects.create(
            user=self.technician1_user,
            employee_id='TEST001',
            full_name='Test Technician One',
            contact='9876543210'
        )

        self.technician2 = Technician.objects.create(
            user=self.technician2_user,
            employee_id='TEST002',
            full_name='Test Technician Two',
            contact='9876543211'
        )

        self.category = Category.objects.create(
            name='MECHANICAL',
            description='Mechanical maintenance'
        )

        self.part = Part.objects.create(
            part_number='TEST-PART-001',
            name='Test Hydraulic Filter'
        )

        self.record1 = self.create_record(
            'TEST-AIR-001',
            self.technician1
        )

        self.record2 = self.create_record(
            'TEST-AIR-002',
            self.technician2
        )

    def create_record(self, aircraft, technician):

        return MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description=(
                'Testing maintenance record with valid defect description.'
            ),
            category=self.category,
            responsible_technician=technician,
            status='OPEN'
        )

    # TEST 1
    def test_technician_sees_only_assigned_records(self):

        self.client.force_authenticate(user=self.technician1_user)

        response = self.client.get(
            reverse('maintenance-record-list')
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [record['id'] for record in response.data]

        self.assertIn(self.record1.id, returned_ids)
        self.assertNotIn(self.record2.id, returned_ids)

    # TEST 2
    def test_technician_cannot_retrieve_other_record(self):

        self.client.force_authenticate(user=self.technician1_user)

        response = self.client.get(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record2.id}
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    # TEST 3
    def test_admin_can_view_all_records(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            reverse('maintenance-record-list')
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [record['id'] for record in response.data]

        self.assertIn(self.record1.id, returned_ids)
        self.assertIn(self.record2.id, returned_ids)

    # TEST 4
    def test_technician_cannot_create_record(self):

        self.client.force_authenticate(user=self.technician1_user)

        response = self.client.post(
            reverse('maintenance-record-list'),
            {
                'aircraft_serial_no': 'TEST-AIR-003',
                'defect_description': (
                    'Testing technician record creation restriction.'
                ),
                'category': self.category.id,
                'responsible_technician': self.technician1.id,
                'status': 'OPEN'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 5
    def test_technician_cannot_delete_own_record(self):

        self.client.force_authenticate(user=self.technician1_user)

        response = self.client.delete(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record1.id}
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

        self.assertTrue(
            MaintenanceRecord.objects.filter(
                id=self.record1.id
            ).exists()
        )

    # TEST 6
    def test_technician_can_update_own_record(self):

        self.client.force_authenticate(user=self.technician1_user)

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record1.id}
            ),
            {'status': 'IN_PROGRESS'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.record1.refresh_from_db()

        self.assertEqual(self.record1.status, 'IN_PROGRESS')

    # TEST 7
    def test_technician_cannot_reassign_record(self):

        self.client.force_authenticate(user=self.technician1_user)

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record1.id}
            ),
            {'responsible_technician': self.technician2.id},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.record1.refresh_from_db()

        self.assertEqual(
            self.record1.responsible_technician,
            self.technician1
        )

    # TEST 8
    def test_technician_cannot_add_parts_to_other_record(self):

        self.client.force_authenticate(user=self.technician1_user)

        response = self.client.post(
            reverse(
                'maintenance-record-parts',
                kwargs={'pk': self.record2.id}
            ),
            {
                'part': self.part.id,
                'quantity': 1
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    # TEST 9
    def test_technician_cannot_view_other_record_parts(self):

        self.client.force_authenticate(user=self.technician1_user)

        response = self.client.get(
            reverse(
                'maintenance-record-parts',
                kwargs={'pk': self.record2.id}
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )


# ============================================================
# TEST 2: TECHNICIAN CONTACT VALIDATION
# ============================================================

class TechnicianContactValidationTests(TestCase):

    def setUp(self):

        self.user = User.objects.create_user(
            username='contact_test_user',
            password='TestPassword@123'
        )

    # TEST 10: Valid contact can be saved.
    def test_valid_contact_is_accepted(self):

        technician = Technician.objects.create(
            user=self.user,
            employee_id='CONTACT001',
            full_name='Contact Test Technician',
            contact='9876543210'
        )

        self.assertEqual(technician.contact, '9876543210')

    # TEST 11: Empty contact fails model validation.
    def test_empty_contact_is_rejected_by_model_validation(self):

        technician = Technician(
            user=self.user,
            employee_id='CONTACT002',
            full_name='Contact Test Technician',
            contact=''
        )

        with self.assertRaises(ValidationError):
            technician.full_clean()

    # TEST 12: Whitespace-only contact fails model validation.
    def test_whitespace_contact_is_rejected_by_model_validation(self):

        technician = Technician(
            user=self.user,
            employee_id='CONTACT003',
            full_name='Contact Test Technician',
            contact='   '
        )

        with self.assertRaises(ValidationError):
            technician.full_clean()

    # TEST 13: Database constraint rejects empty contact.
    def test_database_rejects_empty_contact(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Technician.objects.create(
                    user=self.user,
                    employee_id='CONTACT004',
                    full_name='Contact Test Technician',
                    contact=''
                )


# ============================================================
# TEST 3: MAINTENANCE RECORD BUSINESS RULES
# ============================================================

class MaintenanceBusinessRuleTests(APITestCase):

    def setUp(self):

        # Create administrator.
        self.admin = User.objects.create_user(
            username='business_admin',
            password='TestPassword@123'
        )

        Role.objects.create(
            user=self.admin,
            name='ADMIN'
        )

        # Create technician.
        technician_user = User.objects.create_user(
            username='business_technician',
            password='TestPassword@123'
        )

        Role.objects.create(
            user=technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=technician_user,
            employee_id='BUS001',
            full_name='Business Test Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(
            name='MECHANICAL',
            description='Mechanical maintenance'
        )

        self.part = Part.objects.create(
            part_number='BUS-PART-001',
            name='Business Test Filter'
        )

        self.client.force_authenticate(user=self.admin)

        self.url = reverse('maintenance-record-list')

    # Helper method to create maintenance records.
    def create_record(self, aircraft='BUS-AIR-001'):

        return MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description=(
                'Testing business rule with valid defect description.'
            ),
            category=self.category,
            responsible_technician=self.technician,
            status='OPEN'
        )

    # TEST 14: Responsible technician is mandatory.
    def test_responsible_technician_is_mandatory(self):

        response = self.client.post(
            self.url,
            {
                'aircraft_serial_no': 'BUS-AIR-002',
                'defect_description': (
                    'Testing missing responsible technician.'
                ),
                'category': self.category.id,
                'status': 'OPEN'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertIn(
            'responsible_technician',
            response.data
        )

    # TEST 15: Defect description must contain at least 20 characters.
    def test_short_defect_description_is_rejected(self):

        response = self.client.post(
            self.url,
            {
                'aircraft_serial_no': 'BUS-AIR-003',
                'defect_description': 'Short defect',
                'category': self.category.id,
                'responsible_technician': self.technician.id,
                'status': 'OPEN'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 16: Maximum three active records per aircraft.
    def test_fourth_active_record_is_rejected(self):

        for i in range(3):
            self.create_record()

        response = self.client.post(
            self.url,
            {
                'aircraft_serial_no': 'BUS-AIR-001',
                'defect_description': (
                    'Fourth active maintenance record attempt.'
                ),
                'category': self.category.id,
                'responsible_technician': self.technician.id,
                'status': 'OPEN'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 17: CLOSED record cannot be created directly.
    def test_closed_record_cannot_be_created_directly(self):

        response = self.client.post(
            self.url,
            {
                'aircraft_serial_no': 'BUS-AIR-004',
                'defect_description': (
                    'Testing direct closed record creation.'
                ),
                'category': self.category.id,
                'responsible_technician': self.technician.id,
                'status': 'CLOSED'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 18: Record cannot close without spare parts.
    def test_record_cannot_close_without_parts(self):

        record = self.create_record()

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': record.id}
            ),
            {
                'status': 'CLOSED',
                'date_resolved': '2026-12-26T10:00:00+05:30'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 19: Record cannot close without resolution date.
    def test_record_cannot_close_without_resolution_date(self):

        record = self.create_record()

        PartsUsed.objects.create(
            maintenance_record=record,
            part=self.part,
            quantity=1
        )

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': record.id}
            ),
            {'status': 'CLOSED'},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 20: Record closes successfully with parts and resolution date.
    def test_record_closes_with_parts_and_resolution_date(self):

        record = self.create_record()

        PartsUsed.objects.create(
            maintenance_record=record,
            part=self.part,
            quantity=1
        )

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': record.id}
            ),
            {
                'status': 'CLOSED',
                'date_resolved': '2026-12-26T10:00:00+05:30'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        record.refresh_from_db()

        self.assertEqual(record.status, 'CLOSED')
        self.assertIsNotNone(record.date_resolved)


# ============================================================
# TEST 4: SPARE PARTS CATALOGUE PERMISSIONS
# ============================================================

class PartPermissionTests(APITestCase):

    def setUp(self):
        # Create Admin user
        self.admin = User.objects.create_user(
            username='part_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        # Create Technician user
        self.technician_user = User.objects.create_user(
            username='part_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        # Create a spare part
        self.part = Part.objects.create(
            part_number='TEST-PART-001',
            name='Test Aircraft Filter'
        )

        self.url = reverse('part-list')

    # TEST 21: Admin can view parts
    def test_admin_can_view_parts(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    # TEST 22: Technician can view parts
    def test_technician_can_view_parts(self):
        self.client.force_authenticate(user=self.technician_user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    # TEST 23: Technician cannot create parts
    def test_technician_cannot_create_parts(self):
        self.client.force_authenticate(user=self.technician_user)

        response = self.client.post(
            self.url,
            {
                'part_number': 'TEST-PART-002',
                'name': 'New Test Filter'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 24: Technician cannot update parts
    def test_technician_cannot_update_parts(self):
        self.client.force_authenticate(user=self.technician_user)

        response = self.client.patch(
            reverse(
                'part-detail',
                kwargs={'pk': self.part.id}
            ),
            {'name': 'Updated Filter'},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 25: Technician cannot delete parts
    def test_technician_cannot_delete_parts(self):
        self.client.force_authenticate(user=self.technician_user)

        response = self.client.delete(
            reverse(
                'part-detail',
                kwargs={'pk': self.part.id}
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )


# ============================================================
# TEST 5: SPARE PARTS USAGE
# ============================================================

class PartsUsageTests(APITestCase):

    def setUp(self):
        # Create Admin
        self.admin = User.objects.create_user(
            username='usage_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        # Create first Technician
        self.technician_user = User.objects.create_user(
            username='usage_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='USAGE001',
            full_name='Usage Test Technician',
            contact='9876543210'
        )

        # Create second Technician
        self.other_user = User.objects.create_user(
            username='other_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.other_user,
            name='TECHNICIAN'
        )

        self.other_technician = Technician.objects.create(
            user=self.other_user,
            employee_id='USAGE002',
            full_name='Other Test Technician',
            contact='9876543211'
        )

        self.category = Category.objects.create(
            name='USAGE-TEST',
            description='Parts usage testing'
        )

        self.part = Part.objects.create(
            part_number='USAGE-PART-001',
            name='Test Aircraft Filter'
        )

        self.record = MaintenanceRecord.objects.create(
            aircraft_serial_no='USAGE-AIR-001',
            defect_description='Testing spare parts usage functionality.',
            category=self.category,
            responsible_technician=self.technician,
            status='OPEN'
        )

        self.other_record = MaintenanceRecord.objects.create(
            aircraft_serial_no='USAGE-AIR-002',
            defect_description='Testing technician record ownership.',
            category=self.category,
            responsible_technician=self.other_technician,
            status='OPEN'
        )

        self.url = reverse(
            'maintenance-record-parts',
            kwargs={'pk': self.record.id}
        )

    # TEST 26: Admin can add a part
    def test_admin_can_add_part(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            {
                'part': self.part.id,
                'quantity': 2
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            PartsUsed.objects.filter(
                maintenance_record=self.record,
                part=self.part
            ).exists()
        )

    # TEST 27: Technician can add a part to own record
    def test_technician_can_add_part_to_own_record(self):
        self.client.force_authenticate(user=self.technician_user)

        response = self.client.post(
            self.url,
            {
                'part': self.part.id,
                'quantity': 1
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

    # TEST 28: Technician cannot add part to another technician's record
    def test_technician_cannot_add_part_to_other_record(self):
        self.client.force_authenticate(user=self.technician_user)

        other_url = reverse(
            'maintenance-record-parts',
            kwargs={'pk': self.other_record.id}
        )

        response = self.client.post(
            other_url,
            {
                'part': self.part.id,
                'quantity': 1
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    # TEST 29: Duplicate part cannot be added
    def test_duplicate_part_is_rejected(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            {
                'part': self.part.id,
                'quantity': 2
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            PartsUsed.objects.filter(
                maintenance_record=self.record,
                part=self.part
            ).count(),
            1
        )

    # TEST 30: Parts cannot be added to closed records
    def test_part_cannot_be_added_to_closed_record(self):
        self.record.status = 'CLOSED'
        self.record.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            {
                'part': self.part.id,
                'quantity': 1
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 31: Zero quantity is rejected
    def test_zero_quantity_is_rejected(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            {
                'part': self.part.id,
                'quantity': 0
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 32: Negative quantity is rejected
    def test_negative_quantity_is_rejected(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            {
                'part': self.part.id,
                'quantity': -1
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 33: Admin can retrieve parts used in a record
    def test_admin_can_retrieve_parts_used(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=2
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 1)

    # TEST 34: Technician can retrieve parts from own record
    def test_technician_can_retrieve_own_record_parts(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        self.client.force_authenticate(user=self.technician_user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 1)


# ============================================================
# TEST 6: AUDIT LOG FUNCTIONALITY
# ============================================================

class AuditLogTests(APITestCase):

    def setUp(self):
        # Create Admin
        self.admin = User.objects.create_user(
            username='audit_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        # Create Technician
        self.technician_user = User.objects.create_user(
            username='audit_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='AUDIT001',
            full_name='Audit Test Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(
            name='AUDIT-TEST',
            description='Audit testing category'
        )

        self.part = Part.objects.create(
            part_number='AUDIT-PART-001',
            name='Audit Test Filter'
        )

        self.record_url = reverse('maintenance-record-list')
        self.audit_url = reverse('audit-log-list')

        self.client.force_authenticate(user=self.admin)

    def create_record(self):
        return MaintenanceRecord.objects.create(
            aircraft_serial_no='AUDIT-AIR-001',
            defect_description='Testing audit log functionality.',
            category=self.category,
            responsible_technician=self.technician,
            status='OPEN'
        )

    # TEST 35: Creating a record generates CREATE audit log
    def test_record_creation_generates_audit_log(self):
        response = self.client.post(
            self.record_url,
            {
                'aircraft_serial_no': 'AUDIT-AIR-002',
                'defect_description': 'Testing maintenance record creation.',
                'category': self.category.id,
                'responsible_technician': self.technician.id,
                'status': 'OPEN'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action='CREATE',
                entity='MaintenanceRecord'
            ).exists()
        )

    # TEST 36: Updating a record generates UPDATE audit log
    def test_record_update_generates_audit_log(self):
        record = self.create_record()

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': record.id}
            ),
            {'status': 'IN_PROGRESS'},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action='UPDATE',
                entity='MaintenanceRecord',
                record_id=record.id
            ).exists()
        )

    # TEST 37: Deleting a record generates DELETE audit log
    def test_record_deletion_generates_audit_log(self):
        record = self.create_record()
        record_id = record.id

        response = self.client.delete(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': record.id}
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action='DELETE',
                entity='MaintenanceRecord',
                record_id=record_id
            ).exists()
        )

    # TEST 38: Adding a part generates ADD_PART audit log
    def test_adding_part_generates_audit_log(self):
        record = self.create_record()

        parts_url = reverse(
            'maintenance-record-parts',
            kwargs={'pk': record.id}
        )

        response = self.client.post(
            parts_url,
            {
                'part': self.part.id,
                'quantity': 2
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action='ADD_PART',
                entity='MaintenanceRecord',
                record_id=record.id
            ).exists()
        )

    # TEST 39: Failed record creation does not generate audit log
    def test_failed_record_creation_does_not_generate_audit_log(self):
        response = self.client.post(
            self.record_url,
            {
                'aircraft_serial_no': 'AUDIT-AIR-003',
                'defect_description': 'Testing failed record creation.',
                'category': self.category.id,
                'status': 'OPEN'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            AuditLog.objects.filter(
                action='CREATE',
                entity='MaintenanceRecord'
            ).exists()
        )

    # TEST 40: Technician cannot access audit logs
    def test_technician_cannot_view_audit_logs(self):
        self.client.force_authenticate(
            user=self.technician_user
        )

        response = self.client.get(self.audit_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 41: Audit logs are read-only
    def test_admin_cannot_create_audit_log_directly(self):
        response = self.client.post(
            self.audit_url,
            {
                'action': 'CREATE',
                'entity': 'MaintenanceRecord',
                'record_id': 999,
                'details': {'test': 'manual entry'}
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED
        )

# ============================================================
# TEST 7: OVERDUE MAINTENANCE RECORDS
# ============================================================

class OverdueMaintenanceTests(APITestCase):

    def setUp(self):
        from django.utils import timezone
        from datetime import timedelta

        self.now = timezone.now()
        self.timedelta = timedelta

        # Create Admin
        self.admin = User.objects.create_user(
            username='overdue_admin',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.admin,
            name='ADMIN'
        )

        # Create first Technician
        self.technician_user = User.objects.create_user(
            username='overdue_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='OVERDUE001',
            full_name='Overdue Test Technician',
            contact='9876543210'
        )

        # Create second Technician
        self.other_user = User.objects.create_user(
            username='other_overdue_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.other_user,
            name='TECHNICIAN'
        )

        self.other_technician = Technician.objects.create(
            user=self.other_user,
            employee_id='OVERDUE002',
            full_name='Other Overdue Technician',
            contact='9876543211'
        )

        # Create Category
        self.category = Category.objects.create(
            name='OVERDUE-TEST',
            description='Overdue testing category'
        )

        self.url = reverse('maintenance-record-overdue')

    # Helper method to create maintenance records
    def create_record(
        self,
        aircraft,
        technician,
        record_status,
        days_old
    ):
        record = MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description='Testing overdue maintenance rules.',
            category=self.category,
            responsible_technician=technician,
            status=record_status
        )

        # Set a controlled date_logged value for testing.
        MaintenanceRecord.objects.filter(id=record.id).update(
            date_logged=self.now - self.timedelta(days=days_old)
        )

        record.refresh_from_db()

        return record

    # TEST 42: OPEN record older than 7 days is overdue
    def test_old_open_record_is_overdue(self):
        record = self.create_record(
            'OVERDUE-AIR-001',
            self.technician,
            'OPEN',
            8
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        returned_ids = [item['id'] for item in response.data]

        self.assertIn(record.id, returned_ids)

    # TEST 43: OPEN record less than 7 days old is not overdue
    def test_recent_open_record_is_not_overdue(self):
        record = self.create_record(
            'OVERDUE-AIR-002',
            self.technician,
            'OPEN',
            3
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        returned_ids = [item['id'] for item in response.data]

        self.assertNotIn(record.id, returned_ids)

    # TEST 44: Record exactly at 7-day boundary is not overdue
    def test_record_at_seven_day_boundary_is_not_overdue(self):
        from unittest.mock import patch

        record = self.create_record(
            'OVERDUE-AIR-003',
            self.technician,
            'OPEN',
            7
        )

        self.client.force_authenticate(user=self.admin)

        # Freeze the API's current time to make the boundary exact.
        with patch(
            'maintenance.views.timezone.now',
            return_value=self.now
        ):
            response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        returned_ids = [item['id'] for item in response.data]

        self.assertNotIn(record.id, returned_ids)

    # TEST 45: CLOSED records are not overdue
    def test_closed_record_is_not_overdue(self):
        record = self.create_record(
            'OVERDUE-AIR-004',
            self.technician,
            'CLOSED',
            10
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        returned_ids = [item['id'] for item in response.data]

        self.assertNotIn(record.id, returned_ids)

    # TEST 46: IN_PROGRESS records are not overdue
    def test_in_progress_record_is_not_overdue(self):
        record = self.create_record(
            'OVERDUE-AIR-005',
            self.technician,
            'IN_PROGRESS',
            10
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        returned_ids = [item['id'] for item in response.data]

        self.assertNotIn(record.id, returned_ids)

    # TEST 47: Technician sees only own overdue records
    def test_technician_sees_only_own_overdue_records(self):
        own_record = self.create_record(
            'OVERDUE-AIR-006',
            self.technician,
            'OPEN',
            10
        )

        other_record = self.create_record(
            'OVERDUE-AIR-007',
            self.other_technician,
            'OPEN',
            10
        )

        self.client.force_authenticate(
            user=self.technician_user
        )

        response = self.client.get(self.url)

        returned_ids = [item['id'] for item in response.data]

        self.assertIn(own_record.id, returned_ids)
        self.assertNotIn(other_record.id, returned_ids)

    # TEST 48: Admin can see overdue records from all technicians
    def test_admin_sees_all_overdue_records(self):
        first_record = self.create_record(
            'OVERDUE-AIR-008',
            self.technician,
            'OPEN',
            10
        )

        second_record = self.create_record(
            'OVERDUE-AIR-009',
            self.other_technician,
            'OPEN',
            10
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        returned_ids = [item['id'] for item in response.data]

        self.assertIn(first_record.id, returned_ids)
        self.assertIn(second_record.id, returned_ids)


# ============================================================
# TEST 8: USER CREATION API
# ============================================================

class UserCreationAPITests(APITestCase):

    def setUp(self):

        self.url = reverse('user-create')

        # Create Superuser
        self.superuser = User.objects.create_user(
            username='creation_superuser',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.superuser,
            name='SUPERUSER'
        )

        # Create Admin
        self.admin = User.objects.create_user(
            username='creation_admin',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.admin,
            name='ADMIN'
        )

        # Create Technician
        self.technician_user = User.objects.create_user(
            username='creation_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

    # Helper method for technician creation data
    def technician_data(self, username='new_technician',
                        employee_id='NEWTECH001'):

        return {
            'username': username,
            'email': 'technician@example.com',
            'password': 'StrongPassword@123',
            'role': 'TECHNICIAN',
            'employee_id': employee_id,
            'full_name': 'New Test Technician',
            'contact': '9876543210'
        }

    # TEST 49: Superuser can create Admin
    def test_superuser_can_create_admin(self):

        self.client.force_authenticate(user=self.superuser)

        data = {
            'username': 'new_admin',
            'password': 'StrongPassword@123',
            'role': 'ADMIN'
        }

        response = self.client.post(self.url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        user = User.objects.get(username='new_admin')

        self.assertEqual(user.user_role.name, 'ADMIN')
        self.assertTrue(user.check_password('StrongPassword@123'))

    # TEST 50: Superuser can create Technician
    def test_superuser_can_create_technician(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.post(
            self.url,
            self.technician_data()
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        user = User.objects.get(username='new_technician')

        self.assertEqual(user.user_role.name, 'TECHNICIAN')

        self.assertTrue(
            Technician.objects.filter(
                user=user,
                employee_id='NEWTECH001'
            ).exists()
        )

    # TEST 51: Admin can create Technician
    def test_admin_can_create_technician(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.technician_data(
                username='admin_created_tech',
                employee_id='ADMINTECH001'
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        user = User.objects.get(username='admin_created_tech')

        self.assertEqual(user.user_role.name, 'TECHNICIAN')

    # TEST 52: Admin cannot create another Admin
    def test_admin_cannot_create_admin(self):

        self.client.force_authenticate(user=self.admin)

        data = {
            'username': 'unauthorized_admin',
            'password': 'StrongPassword@123',
            'role': 'ADMIN'
        }

        response = self.client.post(self.url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            User.objects.filter(
                username='unauthorized_admin'
            ).exists()
        )

    # TEST 53: Technician cannot create users
    def test_technician_cannot_create_users(self):

        self.client.force_authenticate(
            user=self.technician_user
        )

        response = self.client.post(
            self.url,
            self.technician_data()
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 54: Technician employee ID is mandatory
    def test_technician_employee_id_is_required(self):

        self.client.force_authenticate(user=self.superuser)

        data = self.technician_data()
        data.pop('employee_id')

        response = self.client.post(self.url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 55: Technician full name is mandatory
    def test_technician_full_name_is_required(self):

        self.client.force_authenticate(user=self.superuser)

        data = self.technician_data()
        data.pop('full_name')

        response = self.client.post(self.url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 56: Technician contact is mandatory
    def test_technician_contact_is_required(self):

        self.client.force_authenticate(user=self.superuser)

        data = self.technician_data()
        data.pop('contact')

        response = self.client.post(self.url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 57: Duplicate username is rejected
    def test_duplicate_username_is_rejected(self):

        self.client.force_authenticate(user=self.superuser)

        data = self.technician_data(
            username='creation_admin',
            employee_id='DUPTECH001'
        )

        response = self.client.post(self.url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 58: Duplicate employee ID is rejected
    def test_duplicate_employee_id_is_rejected(self):

        Technician.objects.create(
            user=None,
            employee_id='DUPLICATE001',
            full_name='Existing Technician',
            contact='9876543211'
        )

        self.client.force_authenticate(user=self.superuser)

        data = self.technician_data(
            username='duplicate_employee_test',
            employee_id='DUPLICATE001'
        )

        response = self.client.post(self.url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 59: Created technician password is hashed
    def test_created_technician_password_is_hashed(self):

        self.client.force_authenticate(user=self.superuser)

        self.client.post(
            self.url,
            self.technician_data(
                username='hashed_password_tech',
                employee_id='HASHEDTECH001'
            )
        )

        user = User.objects.get(
            username='hashed_password_tech'
        )

        self.assertNotEqual(
            user.password,
            'StrongPassword@123'
        )

        self.assertTrue(
            user.check_password('StrongPassword@123')
        )

    # TEST 60: Unauthenticated user cannot create accounts
    def test_unauthenticated_user_cannot_create_accounts(self):

        response = self.client.post(
            self.url,
            self.technician_data()
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )


# ============================================================
# TEST 9: ADMIN ACCOUNT MANAGEMENT
# ============================================================

class AdminAccountManagementTests(APITestCase):

    def setUp(self):

        # Create Superuser
        self.superuser = User.objects.create_user(
            username='management_superuser',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.superuser,
            name='SUPERUSER'
        )

        # Create Admin
        self.admin = User.objects.create_user(
            username='management_admin',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.admin,
            name='ADMIN'
        )

        # Create second Admin
        self.second_admin = User.objects.create_user(
            username='management_admin2',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.second_admin,
            name='ADMIN'
        )

        # Create Technician
        self.technician = User.objects.create_user(
            username='management_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician,
            name='TECHNICIAN'
        )

        self.revoke_url = reverse(
            'revoke-admin',
            kwargs={'user_id': self.admin.id}
        )

        self.reactivate_url = reverse(
            'reactivate-admin',
            kwargs={'user_id': self.admin.id}
        )

    # TEST 61: Superuser can revoke Admin
    def test_superuser_can_revoke_admin(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.post(self.revoke_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.admin.refresh_from_db()

        self.assertFalse(self.admin.is_active)

    # TEST 62: Revoking Admin creates audit log
    def test_revoke_admin_creates_audit_log(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.post(self.revoke_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.superuser,
                action='REVOKE_ADMIN',
                entity='User',
                record_id=self.admin.id
            ).exists()
        )

    # TEST 63: Superuser can reactivate Admin
    def test_superuser_can_reactivate_admin(self):

        self.admin.is_active = False
        self.admin.save()

        self.client.force_authenticate(user=self.superuser)

        response = self.client.post(self.reactivate_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.admin.refresh_from_db()

        self.assertTrue(self.admin.is_active)

    # TEST 64: Reactivating Admin creates audit log
    def test_reactivate_admin_creates_audit_log(self):

        self.admin.is_active = False
        self.admin.save()

        self.client.force_authenticate(user=self.superuser)

        response = self.client.post(self.reactivate_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.superuser,
                action='REACTIVATE_ADMIN',
                entity='User',
                record_id=self.admin.id
            ).exists()
        )

    # TEST 65: Admin cannot revoke another Admin
    def test_admin_cannot_revoke_another_admin(self):

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'revoke-admin',
            kwargs={'user_id': self.second_admin.id}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

        self.second_admin.refresh_from_db()

        self.assertTrue(self.second_admin.is_active)

    # TEST 66: Technician cannot revoke Admin
    def test_technician_cannot_revoke_admin(self):

        self.client.force_authenticate(user=self.technician)

        response = self.client.post(self.revoke_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

        self.admin.refresh_from_db()

        self.assertTrue(self.admin.is_active)

    # TEST 67: Technician cannot reactivate Admin
    def test_technician_cannot_reactivate_admin(self):

        self.admin.is_active = False
        self.admin.save()

        self.client.force_authenticate(user=self.technician)

        response = self.client.post(self.reactivate_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

        self.admin.refresh_from_db()

        self.assertFalse(self.admin.is_active)

    # TEST 68: Revoking a nonexistent user returns 404
    def test_revoke_nonexistent_user_returns_404(self):

        self.client.force_authenticate(user=self.superuser)

        url = reverse(
            'revoke-admin',
            kwargs={'user_id': 999999}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    # TEST 69: Reactivating a nonexistent user returns 404
    def test_reactivate_nonexistent_user_returns_404(self):

        self.client.force_authenticate(user=self.superuser)

        url = reverse(
            'reactivate-admin',
            kwargs={'user_id': 999999}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    # TEST 70: Cannot revoke a Technician account
    def test_cannot_revoke_technician_account(self):

        self.client.force_authenticate(user=self.superuser)

        url = reverse(
            'revoke-admin',
            kwargs={'user_id': self.technician.id}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.technician.refresh_from_db()

        self.assertTrue(self.technician.is_active)

    # TEST 71: Cannot reactivate a Technician account
    def test_cannot_reactivate_technician_account(self):

        self.technician.is_active = False
        self.technician.save()

        self.client.force_authenticate(user=self.superuser)

        url = reverse(
            'reactivate-admin',
            kwargs={'user_id': self.technician.id}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.technician.refresh_from_db()

        self.assertFalse(self.technician.is_active)

    # TEST 72: Reactivating an already active Admin
    # does not create another audit log.
    def test_reactivating_active_admin_does_not_create_audit_log(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.post(self.reactivate_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertFalse(
            AuditLog.objects.filter(
                user=self.superuser,
                action='REACTIVATE_ADMIN',
                record_id=self.admin.id
            ).exists()
        )

    # TEST 73: Revoked Admin cannot authenticate
    def test_revoked_admin_cannot_authenticate(self):

        self.client.force_authenticate(user=self.superuser)

        self.client.post(self.revoke_url)

        self.client.force_authenticate(user=None)

        response = self.client.post(
            reverse('token_obtain_pair'),
            {
                'username': 'management_admin',
                'password': 'TestPassword@123'
            }
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # TEST 74: Reactivated Admin can authenticate again
    def test_reactivated_admin_can_authenticate(self):

        self.admin.is_active = False
        self.admin.save()

        self.client.force_authenticate(user=self.superuser)

        self.client.post(self.reactivate_url)

        self.client.force_authenticate(user=None)

        response = self.client.post(
            reverse('token_obtain_pair'),
            {
                'username': 'management_admin',
                'password': 'TestPassword@123'
            }
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )


# ============================================================
# TEST 10: DASHBOARD SUMMARY API
# ============================================================

class DashboardSummaryTests(APITestCase):

    def setUp(self):

        self.url = reverse('dashboard-summary')

        # Create Admin
        self.admin = User.objects.create_user(
            username='dashboard_admin',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.admin,
            name='ADMIN'
        )

        # Create Superuser
        self.superuser = User.objects.create_user(
            username='dashboard_superuser',
            password='TestPassword@123',
            is_superuser=True
        )
        Role.objects.create(
            user=self.superuser,
            name='SUPERUSER'
        )

        # Create Technician
        self.technician_user = User.objects.create_user(
            username='dashboard_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='DASH001',
            full_name='Dashboard Test Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(
            name='DASHBOARD-TEST',
            description='Dashboard testing category'
        )

    # Helper method to create maintenance records
    def create_record(self, aircraft, record_status):

        return MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description='Testing dashboard summary statistics.',
            category=self.category,
            responsible_technician=self.technician,
            status=record_status
        )

    # TEST 75: Dashboard returns correct record counts
    def test_dashboard_returns_correct_statistics(self):

        self.create_record('DASH-AIR-001', 'OPEN')
        self.create_record('DASH-AIR-002', 'OPEN')
        self.create_record('DASH-AIR-003', 'IN_PROGRESS')
        self.create_record('DASH-AIR-004', 'CLOSED')

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['total_records'], 4)
        self.assertEqual(response.data['open_records'], 2)
        self.assertEqual(response.data['in_progress_records'], 1)
        self.assertEqual(response.data['closed_records'], 1)

    # TEST 76: Empty database returns zero counts
    def test_dashboard_returns_zero_when_no_records_exist(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['total_records'], 0)
        self.assertEqual(response.data['open_records'], 0)
        self.assertEqual(response.data['in_progress_records'], 0)
        self.assertEqual(response.data['closed_records'], 0)

    # TEST 77: Admin can access dashboard
    def test_admin_can_access_dashboard(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    # TEST 78: Superuser can access dashboard
    def test_superuser_can_access_dashboard(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    # TEST 79: Technician cannot access dashboard
    def test_technician_cannot_access_dashboard(self):

        self.client.force_authenticate(
            user=self.technician_user
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 80: Unauthenticated user cannot access dashboard
    def test_unauthenticated_user_cannot_access_dashboard(self):

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )


# ============================================================
# TEST 11: AIRCRAFT AND CATEGORY STATISTICS APIs
# ============================================================

class MaintenanceStatisticsTests(APITestCase):

    def setUp(self):

        self.aircraft_url = reverse('aircraft-statistics')
        self.category_url = reverse('category-statistics')

        # Create Admin
        self.admin = User.objects.create_user(
            username='stats_admin',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.admin,
            name='ADMIN'
        )

        # Create Superuser
        self.superuser = User.objects.create_user(
            username='stats_superuser',
            password='TestPassword@123',
            is_superuser=True
        )
        Role.objects.create(
            user=self.superuser,
            name='SUPERUSER'
        )

        # Create Technician
        self.technician_user = User.objects.create_user(
            username='stats_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='STAT001',
            full_name='Statistics Test Technician',
            contact='9876543210'
        )

        # Create categories
        self.category_a = Category.objects.create(
            name='A-ENGINE',
            description='Engine maintenance testing category'
        )

        self.category_b = Category.objects.create(
            name='B-HYDRAULIC',
            description='Hydraulic maintenance testing category'
        )

    # Helper method to create maintenance records
    def create_record(self, aircraft, category, record_status):

        return MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description='Testing maintenance statistics API.',
            category=category,
            responsible_technician=self.technician,
            status=record_status
        )

    # TEST 81: Aircraft statistics return correct counts
    def test_aircraft_statistics_return_correct_counts(self):

        self.create_record('AIR-101', self.category_a, 'OPEN')
        self.create_record('AIR-101', self.category_a, 'OPEN')
        self.create_record('AIR-101', self.category_a, 'CLOSED')
        self.create_record('AIR-102', self.category_b, 'IN_PROGRESS')

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.aircraft_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(len(response.data), 2)

        self.assertEqual(response.data[0]['aircraft_serial_no'], 'AIR-101')
        self.assertEqual(response.data[0]['total_records'], 3)
        self.assertEqual(response.data[0]['open_records'], 2)
        self.assertEqual(response.data[0]['in_progress_records'], 0)
        self.assertEqual(response.data[0]['closed_records'], 1)

        self.assertEqual(response.data[1]['aircraft_serial_no'], 'AIR-102')
        self.assertEqual(response.data[1]['total_records'], 1)
        self.assertEqual(response.data[1]['in_progress_records'], 1)

    # TEST 82: Aircraft statistics are ordered by aircraft serial number
    def test_aircraft_statistics_are_ordered(self):

        self.create_record('AIR-103', self.category_a, 'OPEN')
        self.create_record('AIR-101', self.category_a, 'OPEN')
        self.create_record('AIR-102', self.category_a, 'OPEN')

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.aircraft_url)

        aircraft_list = [
            item['aircraft_serial_no']
            for item in response.data
        ]

        self.assertEqual(
            aircraft_list,
            ['AIR-101', 'AIR-102', 'AIR-103']
        )

    # TEST 83: Category statistics return correct counts
    def test_category_statistics_return_correct_counts(self):

        self.create_record('AIR-101', self.category_a, 'OPEN')
        self.create_record('AIR-102', self.category_a, 'CLOSED')
        self.create_record('AIR-103', self.category_a, 'IN_PROGRESS')
        self.create_record('AIR-104', self.category_b, 'OPEN')

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.category_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(len(response.data), 2)

        self.assertEqual(response.data[0]['category__name'], 'A-ENGINE')
        self.assertEqual(response.data[0]['total_records'], 3)
        self.assertEqual(response.data[0]['open_records'], 1)
        self.assertEqual(response.data[0]['in_progress_records'], 1)
        self.assertEqual(response.data[0]['closed_records'], 1)

        self.assertEqual(response.data[1]['category__name'], 'B-HYDRAULIC')
        self.assertEqual(response.data[1]['total_records'], 1)
        self.assertEqual(response.data[1]['open_records'], 1)

    # TEST 84: Category statistics are ordered by category name
    def test_category_statistics_are_ordered(self):

        self.create_record('AIR-101', self.category_b, 'OPEN')
        self.create_record('AIR-102', self.category_a, 'OPEN')

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.category_url)

        category_list = [
            item['category__name']
            for item in response.data
        ]

        self.assertEqual(
            category_list,
            ['A-ENGINE', 'B-HYDRAULIC']
        )

    # TEST 85: Admin can access both statistics APIs
    def test_admin_can_access_statistics_apis(self):

        self.client.force_authenticate(user=self.admin)

        aircraft_response = self.client.get(self.aircraft_url)
        category_response = self.client.get(self.category_url)

        self.assertEqual(
            aircraft_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            category_response.status_code,
            status.HTTP_200_OK
        )

    # TEST 86: Superuser can access both statistics APIs
    def test_superuser_can_access_statistics_apis(self):

        self.client.force_authenticate(user=self.superuser)

        aircraft_response = self.client.get(self.aircraft_url)
        category_response = self.client.get(self.category_url)

        self.assertEqual(
            aircraft_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            category_response.status_code,
            status.HTTP_200_OK
        )

    # TEST 87: Technician cannot access statistics APIs
    def test_technician_cannot_access_statistics_apis(self):

        self.client.force_authenticate(user=self.technician_user)

        aircraft_response = self.client.get(self.aircraft_url)
        category_response = self.client.get(self.category_url)

        self.assertEqual(
            aircraft_response.status_code,
            status.HTTP_403_FORBIDDEN
        )

        self.assertEqual(
            category_response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 88: Unauthenticated user cannot access statistics APIs
    def test_unauthenticated_user_cannot_access_statistics_apis(self):

        aircraft_response = self.client.get(self.aircraft_url)
        category_response = self.client.get(self.category_url)

        self.assertEqual(
            aircraft_response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

        self.assertEqual(
            category_response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )


# ============================================================
# TEST 12: OVERDUE MAINTENANCE STATISTICS API
# ============================================================

class OverdueStatisticsTests(APITestCase):

    def setUp(self):

        self.url = reverse('overdue-statistics')

        # Create Admin
        self.admin = User.objects.create_user(
            username='overdue_stats_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        # Create Superuser
        self.superuser = User.objects.create_user(
            username='overdue_stats_superuser',
            password='TestPassword@123',
            is_superuser=True
        )
        Role.objects.create(user=self.superuser, name='SUPERUSER')

        # Create Technician
        self.technician_user = User.objects.create_user(
            username='overdue_stats_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.category = Category.objects.create(
            name='OVERDUE-STATS-TEST',
            description='Overdue statistics testing category'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='OVD001',
            full_name='Overdue Statistics Technician',
            contact='9876543210'
        )

    # Helper method to create records
    def create_record(self, aircraft, record_status, days_old):

        record = MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description='Testing overdue statistics functionality.',
            category=self.category,
            responsible_technician=self.technician,
            status=record_status
        )

        # Set the record's logged date for testing
        MaintenanceRecord.objects.filter(
            id=record.id
        ).update(
            date_logged=timezone.now() - timedelta(days=days_old)
        )

        return record

    # TEST 89: Correct overdue count
    def test_returns_correct_overdue_count(self):

        self.create_record('OVD-AIR-001', 'OPEN', 10)
        self.create_record('OVD-AIR-002', 'OPEN', 15)
        self.create_record('OVD-AIR-003', 'OPEN', 3)

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_overdue_records'], 2)

    # TEST 90: Closed records are excluded
    def test_closed_records_are_not_counted(self):

        self.create_record('OVD-AIR-004', 'CLOSED', 15)

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_overdue_records'], 0)

    # TEST 91: In-progress records are excluded
    def test_in_progress_records_are_not_counted(self):

        self.create_record('OVD-AIR-005', 'IN_PROGRESS', 15)

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_overdue_records'], 0)

    # TEST 92: Superuser can access overdue statistics
    def test_superuser_can_access_overdue_statistics(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # TEST 93: Technician cannot access overdue statistics
    def test_technician_cannot_access_overdue_statistics(self):

        self.client.force_authenticate(user=self.technician_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # TEST 94: Unauthenticated user cannot access overdue statistics
    def test_unauthenticated_user_cannot_access_overdue_statistics(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# ============================================================
# TEST 13: SPARE PARTS STATISTICS API
# ============================================================

class SparePartsStatisticsTests(APITestCase):

    def setUp(self):

        self.url = reverse('spare-parts-statistics')

        self.admin = User.objects.create_user(
            username='parts_stats_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        self.superuser = User.objects.create_user(
            username='parts_stats_superuser',
            password='TestPassword@123',
            is_superuser=True
        )
        Role.objects.create(user=self.superuser, name='SUPERUSER')

        self.technician_user = User.objects.create_user(
            username='parts_stats_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='PST001',
            full_name='Parts Statistics Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(
            name='PARTS-STATS-TEST',
            description='Parts statistics testing category'
        )

    def create_part(self, part_number):

        return Part.objects.create(
            part_number=part_number,
            name=f'Test Part {part_number}',
            description='Part created for statistics testing.'
        )

    def create_record(self):

        return MaintenanceRecord.objects.create(
            aircraft_serial_no='PST-AIR-001',
            defect_description='Testing spare parts statistics functionality.',
            category=self.category,
            responsible_technician=self.technician
        )

    # TEST 95: Correct catalogue, usage and quantity statistics
    def test_returns_correct_spare_parts_statistics(self):

        part1 = self.create_part('PST-PART-001')
        part2 = self.create_part('PST-PART-002')

        record = self.create_record()

        PartsUsed.objects.create(
            maintenance_record=record,
            part=part1,
            quantity=3
        )

        PartsUsed.objects.create(
            maintenance_record=record,
            part=part2,
            quantity=5
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_parts_in_catalogue'], 2)
        self.assertEqual(response.data['total_usage_entries'], 2)
        self.assertEqual(response.data['total_quantity_used'], 8)

    # TEST 96: Empty database returns zero statistics
    def test_returns_zero_when_no_parts_exist(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_parts_in_catalogue'], 0)
        self.assertEqual(response.data['total_usage_entries'], 0)
        self.assertEqual(response.data['total_quantity_used'], 0)

    # TEST 97: Superuser can access statistics
    def test_superuser_can_access_statistics(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # TEST 98: Technician cannot access statistics
    def test_technician_cannot_access_statistics(self):

        self.client.force_authenticate(user=self.technician_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # TEST 99: Unauthenticated user cannot access statistics
    def test_unauthenticated_user_cannot_access_statistics(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# ============================================================
# TEST 14: MONTHLY MAINTENANCE STATISTICS API
# ============================================================

class MonthlyMaintenanceStatisticsTests(APITestCase):

    def setUp(self):

        self.url = reverse('monthly-statistics')

        self.admin = User.objects.create_user(
            username='monthly_stats_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        self.superuser = User.objects.create_user(
            username='monthly_stats_superuser',
            password='TestPassword@123',
            is_superuser=True
        )
        Role.objects.create(user=self.superuser, name='SUPERUSER')

        self.technician_user = User.objects.create_user(
            username='monthly_stats_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='MST001',
            full_name='Monthly Statistics Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(
            name='MONTHLY-STATS-TEST',
            description='Monthly statistics testing category'
        )

    def create_record(self, aircraft, record_status, logged_date):

        record = MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description='Testing monthly maintenance statistics.',
            category=self.category,
            responsible_technician=self.technician,
            status=record_status
        )

        MaintenanceRecord.objects.filter(
            id=record.id
        ).update(date_logged=logged_date)

        return record

    # TEST 100: Correct monthly status counts
    def test_returns_correct_monthly_statistics(self):

        first_month = timezone.datetime(2026, 10, 10, tzinfo=timezone.get_current_timezone())

        self.create_record('MST-AIR-001', 'OPEN', first_month)
        self.create_record('MST-AIR-002', 'OPEN', first_month)
        self.create_record('MST-AIR-003', 'IN_PROGRESS', first_month)
        self.create_record('MST-AIR-004', 'CLOSED', first_month)

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

        monthly = response.data[0]

        self.assertEqual(monthly['total_records'], 4)
        self.assertEqual(monthly['open_records'], 2)
        self.assertEqual(monthly['in_progress_records'], 1)
        self.assertEqual(monthly['closed_records'], 1)

    # TEST 101: Records from different months are grouped separately
    def test_groups_records_by_month(self):

        october = timezone.datetime(2026, 10, 10, tzinfo=timezone.get_current_timezone())
        november = timezone.datetime(2026, 11, 10, tzinfo=timezone.get_current_timezone())

        self.create_record('MST-AIR-005', 'OPEN', october)
        self.create_record('MST-AIR-006', 'CLOSED', november)

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(response.data[0]['total_records'], 1)
        self.assertEqual(response.data[1]['total_records'], 1)

    # TEST 102: Empty database returns an empty list
    def test_returns_empty_list_when_no_records_exist(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    # TEST 103: Superuser can access monthly statistics
    def test_superuser_can_access_monthly_statistics(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # TEST 104: Technician cannot access monthly statistics
    def test_technician_cannot_access_monthly_statistics(self):

        self.client.force_authenticate(user=self.technician_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # TEST 105: Unauthenticated user cannot access monthly statistics
    def test_unauthenticated_user_cannot_access_monthly_statistics(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# ============================================================
# TEST 15: MONTHLY CSV AND PDF REPORTS
# ============================================================

class MonthlyMaintenanceReportTests(APITestCase):

    def setUp(self):

        self.csv_url = reverse('monthly-maintenance-csv')
        self.pdf_url = reverse('monthly-maintenance-pdf')

        # Create Admin
        self.admin = User.objects.create_user(
            username='report_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        # Create Superuser
        self.superuser = User.objects.create_user(
            username='report_superuser',
            password='TestPassword@123',
            is_superuser=True
        )
        Role.objects.create(user=self.superuser, name='SUPERUSER')

        # Create Technician
        self.technician_user = User.objects.create_user(
            username='report_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='RPT001',
            full_name='Report Test Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(
            name='REPORT-TEST',
            description='Monthly report testing category'
        )

    # Helper method to create records with specific dates
    def create_record(self, aircraft, record_status, logged_date):

        record = MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description='Testing monthly maintenance reports.',
            category=self.category,
            responsible_technician=self.technician,
            status=record_status
        )

        MaintenanceRecord.objects.filter(
            id=record.id
        ).update(date_logged=logged_date)

        return record

    # TEST 106: CSV report is generated successfully
    def test_csv_report_generation(self):

        self.create_record(
            'RPT-AIR-001',
            'OPEN',
            timezone.datetime(
                2026, 12, 10,
                tzinfo=timezone.get_current_timezone()
            )
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            self.csv_url,
            {'month': 12, 'year': 2026}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('RPT-AIR-001', response.content.decode())

    # TEST 107: PDF report is generated successfully
    def test_pdf_report_generation(self):

        self.create_record(
            'RPT-AIR-002',
            'OPEN',
            timezone.datetime(
                2026, 12, 10,
                tzinfo=timezone.get_current_timezone()
            )
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            self.pdf_url,
            {'month': 12, 'year': 2026}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    # TEST 108: CSV report filters records by month and year
    def test_csv_report_filters_correct_month_and_year(self):

        december = timezone.datetime(
            2026, 12, 10,
            tzinfo=timezone.get_current_timezone()
        )

        november = timezone.datetime(
            2026, 11, 10,
            tzinfo=timezone.get_current_timezone()
        )

        self.create_record('RPT-DEC-001', 'OPEN', december)
        self.create_record('RPT-NOV-001', 'CLOSED', november)

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            self.csv_url,
            {'month': 12, 'year': 2026}
        )

        content = response.content.decode()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('RPT-DEC-001', content)
        self.assertNotIn('RPT-NOV-001', content)

    # TEST 109: Missing month or year is rejected
    def test_report_rejects_missing_parameters(self):

        self.client.force_authenticate(user=self.admin)

        csv_response = self.client.get(
            self.csv_url,
            {'month': 12}
        )

        pdf_response = self.client.get(
            self.pdf_url,
            {'year': 2026}
        )

        self.assertEqual(
            csv_response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            pdf_response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 110: Invalid month and year are rejected
    def test_report_rejects_invalid_parameters(self):

        self.client.force_authenticate(user=self.admin)

        invalid_month = self.client.get(
            self.csv_url,
            {'month': 13, 'year': 2026}
        )

        invalid_year = self.client.get(
            self.pdf_url,
            {'month': 12, 'year': 'invalid'}
        )

        self.assertEqual(
            invalid_month.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            invalid_year.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # TEST 111: Superuser can access monthly reports
    def test_superuser_can_access_monthly_reports(self):

        self.client.force_authenticate(user=self.superuser)

        response = self.client.get(
            self.csv_url,
            {'month': 12, 'year': 2026}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # TEST 112: Technician cannot access monthly reports
    def test_technician_cannot_access_monthly_reports(self):

        self.client.force_authenticate(user=self.technician_user)

        response = self.client.get(
            self.csv_url,
            {'month': 12, 'year': 2026}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 113: Unauthenticated user cannot access monthly reports
    def test_unauthenticated_user_cannot_access_monthly_reports(self):

        response = self.client.get(
            self.csv_url,
            {'month': 12, 'year': 2026}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )


# ============================================================
# TEST 16: POSTGRESQL REPLICATION STATUS API
# ============================================================

from unittest.mock import patch, MagicMock


class ReplicationStatusTests(APITestCase):

    def setUp(self):

        self.url = reverse('replication-status')

        # Create Admin
        self.admin = User.objects.create_user(
            username='replication_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        # Create Superuser
        self.superuser = User.objects.create_user(
            username='replication_superuser',
            password='TestPassword@123',
            is_superuser=True
        )
        Role.objects.create(user=self.superuser, name='SUPERUSER')

        # Create Technician
        self.technician_user = User.objects.create_user(
            username='replication_technician',
            password='TestPassword@123'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

    # TEST 114: Connected replica returns replication details
    @patch('maintenance.views.connection.cursor')
    def test_returns_connected_replica_details(self, mock_cursor):

        cursor_instance = MagicMock()
        mock_cursor.return_value.__enter__.return_value = cursor_instance

        cursor_instance.fetchone.return_value = (
            'aircraft_replica',
            '127.0.0.1',
            'streaming',
            'async',
            None,
            None,
            None
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['connected'])
        self.assertEqual(
            response.data['application_name'],
            'aircraft_replica'
        )
        self.assertEqual(response.data['client_address'], '127.0.0.1')
        self.assertEqual(response.data['state'], 'streaming')
        self.assertEqual(response.data['sync_mode'], 'async')
        self.assertIsNone(response.data['write_lag'])
        self.assertIsNone(response.data['flush_lag'])
        self.assertIsNone(response.data['replay_lag'])

    # TEST 115: No replica returns disconnected status
    @patch('maintenance.views.connection.cursor')
    def test_returns_disconnected_when_no_replica_exists(self, mock_cursor):

        cursor_instance = MagicMock()
        mock_cursor.return_value.__enter__.return_value = cursor_instance

        cursor_instance.fetchone.return_value = None

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['connected'])
        self.assertEqual(
            response.data['message'],
            'No replica is currently connected.'
        )

    # TEST 116: Superuser can access replication status
    @patch('maintenance.views.connection.cursor')
    def test_superuser_can_access_replication_status(self, mock_cursor):

        cursor_instance = MagicMock()
        mock_cursor.return_value.__enter__.return_value = cursor_instance

        cursor_instance.fetchone.return_value = None

        self.client.force_authenticate(user=self.superuser)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # TEST 117: Technician cannot access replication status
    def test_technician_cannot_access_replication_status(self):

        self.client.force_authenticate(user=self.technician_user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 118: Unauthenticated user cannot access replication status
    def test_unauthenticated_user_cannot_access_replication_status(self):

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

# ============================================================
# TEST 17: AIRCRAFT AND CATEGORY STATISTICS APIs
# ============================================================

class AircraftAndCategoryStatisticsTests(APITestCase):

    def setUp(self):

        self.aircraft_url = reverse('aircraft-statistics')
        self.category_url = reverse('category-statistics')

        # Create Superuser
        self.superuser = User.objects.create_user(
            username='statistics_superuser',
            password='TestPassword@123',
            is_superuser=True
        )
        Role.objects.create(user=self.superuser, name='SUPERUSER')

        # Create Admin
        self.admin = User.objects.create_user(
            username='statistics_admin',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        # Create Technician
        self.technician = User.objects.create_user(
            username='statistics_technician',
            password='TestPassword@123'
        )
        Role.objects.create(user=self.technician, name='TECHNICIAN')

        # Create Technician Profile
        self.technician_profile = Technician.objects.create(
            user=self.technician,
            employee_id='STAT-001',
            full_name='Statistics Technician',
            contact='9876543210'
        )

        # Create Categories
        self.category1 = Category.objects.create(name='Engine')
        self.category2 = Category.objects.create(name='Hydraulic')

    def create_record(self, aircraft, category, status_value):

        return MaintenanceRecord.objects.create(
            aircraft_serial_no=aircraft,
            defect_description=(
                'This is a sufficiently detailed defect description '
                'for statistics testing purposes.'
            ),
            category=category,
            responsible_technician=self.technician_profile,
            status=status_value
        )

    # TEST 119: Aircraft statistics return correct counts
    def test_aircraft_statistics_return_correct_counts(self):

        self.create_record('AIR-101', self.category1, 'OPEN')
        self.create_record('AIR-101', self.category1, 'CLOSED')
        self.create_record('AIR-102', self.category2, 'IN_PROGRESS')

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.aircraft_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        aircraft_101 = next(
            item for item in response.data
            if item['aircraft_serial_no'] == 'AIR-101'
        )

        self.assertEqual(aircraft_101['total_records'], 2)
        self.assertEqual(aircraft_101['open_records'], 1)
        self.assertEqual(aircraft_101['in_progress_records'], 0)
        self.assertEqual(aircraft_101['closed_records'], 1)

    # TEST 120: Category statistics return correct counts
    def test_category_statistics_return_correct_counts(self):

        self.create_record('AIR-101', self.category1, 'OPEN')
        self.create_record('AIR-102', self.category1, 'CLOSED')
        self.create_record('AIR-103', self.category2, 'IN_PROGRESS')

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.category_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        engine = next(
            item for item in response.data
            if item['category__name'] == 'Engine'
        )

        self.assertEqual(engine['total_records'], 2)
        self.assertEqual(engine['open_records'], 1)
        self.assertEqual(engine['in_progress_records'], 0)
        self.assertEqual(engine['closed_records'], 1)

    # TEST 121: Aircraft statistics return empty result
    def test_aircraft_statistics_return_empty_result(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.aircraft_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    # TEST 122: Category statistics return empty result
    def test_category_statistics_return_empty_result(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.category_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    # TEST 123: Superuser can access both statistics APIs
    def test_superuser_can_access_both_statistics_apis(self):

        self.client.force_authenticate(user=self.superuser)

        aircraft_response = self.client.get(self.aircraft_url)
        category_response = self.client.get(self.category_url)

        self.assertEqual(
            aircraft_response.status_code,
            status.HTTP_200_OK
        )
        self.assertEqual(
            category_response.status_code,
            status.HTTP_200_OK
        )

    # TEST 124: Technician cannot access either statistics API
    def test_technician_cannot_access_statistics_apis(self):

        self.client.force_authenticate(user=self.technician)

        aircraft_response = self.client.get(self.aircraft_url)
        category_response = self.client.get(self.category_url)

        self.assertEqual(
            aircraft_response.status_code,
            status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            category_response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # TEST 125: Unauthenticated user cannot access either API
    def test_unauthenticated_user_cannot_access_statistics_apis(self):

        aircraft_response = self.client.get(self.aircraft_url)
        category_response = self.client.get(self.category_url)

        self.assertEqual(
            aircraft_response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
        self.assertEqual(
            category_response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )


class MaintenanceRecordSearchFilterOrderingTests(APITestCase):

    def setUp(self):
        from django.contrib.auth.models import User
        from django.utils import timezone
        from datetime import timedelta

        # 1. Create users and roles
        self.superuser = User.objects.create_user(
            username='search_superuser',
            password='TestPass123!'
        )
        Role.objects.create(
            user=self.superuser,
            name='SUPERUSER'
        )

        self.technician = User.objects.create_user(
            username='search_technician',
            password='TestPass123!'
        )
        Role.objects.create(
            user=self.technician,
            name='TECHNICIAN'
        )

        self.other_technician = User.objects.create_user(
            username='other_search_technician',
            password='TestPass123!'
        )
        Role.objects.create(
            user=self.other_technician,
            name='TECHNICIAN'
        )

        # 2. Create technician profiles
        self.technician_profile = Technician.objects.create(
            user=self.technician,
            employee_id='SEARCH001',
            full_name='Search Technician',
            contact='9876543210'
        )

        self.other_technician_profile = Technician.objects.create(
            user=self.other_technician,
            employee_id='SEARCH002',
            full_name='Other Search Technician',
            contact='9876543211'
        )

        # 3. Create categories
        self.category = Category.objects.create(
            name='Search Engine'
        )

        self.other_category = Category.objects.create(
            name='Search Electrical'
        )

        # 4. Create maintenance records
        self.now = timezone.now()

        self.record1 = MaintenanceRecord.objects.create(
            aircraft_serial_no='SEARCH-AIR-101',
            defect_description='Hydraulic system leakage during inspection',
            category=self.category,
            responsible_technician=self.technician_profile,
            status='OPEN'
        )

        self.record2 = MaintenanceRecord.objects.create(
            aircraft_serial_no='SEARCH-AIR-102',
            defect_description='Electrical system malfunction during inspection',
            category=self.other_category,
            responsible_technician=self.technician_profile,
            status='IN_PROGRESS'
        )

        self.record3 = MaintenanceRecord.objects.create(
            aircraft_serial_no='SEARCH-AIR-103',
            defect_description='Engine inspection and maintenance required',
            category=self.category,
            responsible_technician=self.other_technician_profile,
            status='OPEN'
        )

        self.record4 = MaintenanceRecord.objects.create(
            aircraft_serial_no='SEARCH-AIR-104',
            defect_description='Landing gear inspection completed successfully',
            category=self.other_category,
            responsible_technician=self.technician_profile,
            status='CLOSED',
            date_resolved=self.now
        )

        # 5. Explicitly update dates in the database.
        # This handles auto_now_add=True on date_logged.
        MaintenanceRecord.objects.filter(
            pk=self.record1.pk
        ).update(
            date_logged=self.now - timedelta(days=10)
        )

        MaintenanceRecord.objects.filter(
            pk=self.record2.pk
        ).update(
            date_logged=self.now - timedelta(days=5)
        )

        MaintenanceRecord.objects.filter(
            pk=self.record3.pk
        ).update(
            date_logged=self.now - timedelta(days=2)
        )

        MaintenanceRecord.objects.filter(
            pk=self.record4.pk
        ).update(
            date_logged=self.now - timedelta(days=1)
        )

        # 6. API endpoint and authentication
        self.url = reverse('maintenance-record-list')
        self.client.force_authenticate(user=self.superuser)

    # TEST 1: Search by aircraft serial number
    def test_search_by_aircraft_serial_number(self):
        response = self.client.get(
            self.url,
            {'search': 'SEARCH-AIR-101'}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]['aircraft_serial_no'],
            'SEARCH-AIR-101'
        )

    # TEST 2: Search with no matching result
    def test_search_with_no_matching_result(self):
        response = self.client.get(
            self.url,
            {'search': 'NONEXISTENT-AIRCRAFT'}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)

    # TEST 3: Filter by status
    def test_filter_by_status(self):
        response = self.client.get(
            self.url,
            {'status': 'OPEN'}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

        for record in response.data:
            self.assertEqual(record['status'], 'OPEN')

    # TEST 4: Filter by category
    def test_filter_by_category(self):
        response = self.client.get(
            self.url,
            {'category': self.category.id}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

        for record in response.data:
            self.assertEqual(
                record['category'],
                self.category.id
            )

    # TEST 5: Filter by responsible technician
    def test_filter_by_responsible_technician(self):
        response = self.client.get(
            self.url,
            {'responsible_technician': self.technician_profile.id}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 3)

        for record in response.data:
            self.assertEqual(
                record['responsible_technician'],
                self.technician_profile.id
            )

    # TEST 6: Filter records logged after a date
    def test_filter_by_date_logged_after(self):
        date_after = (
            self.now - timedelta(days=6)
        ).date().isoformat()

        response = self.client.get(
            self.url,
            {'date_logged_after': date_after}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 3)

    # TEST 7: Filter records logged before a date
    def test_filter_by_date_logged_before(self):
        date_before = (
            self.now - timedelta(days=4)
        ).date().isoformat()

        response = self.client.get(
            self.url,
            {'date_logged_before': date_before}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

    # TEST 8: Combine status and category filters
    def test_combined_status_and_category_filter(self):
        response = self.client.get(
            self.url,
            {
                'status': 'OPEN',
                'category': self.category.id
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

        for record in response.data:
            self.assertEqual(record['status'], 'OPEN')
            self.assertEqual(
                record['category'],
                self.category.id
            )

    # TEST 9: Order by date logged ascending
    def test_order_by_date_logged_ascending(self):
        response = self.client.get(
            self.url,
            {'ordering': 'date_logged'}
        )

        self.assertEqual(response.status_code, 200)

        dates = [
            record['date_logged']
            for record in response.data
        ]

        self.assertEqual(dates, sorted(dates))

    # TEST 10: Order by date logged descending
    def test_order_by_date_logged_descending(self):
        response = self.client.get(
            self.url,
            {'ordering': '-date_logged'}
        )

        self.assertEqual(response.status_code, 200)

        dates = [
            record['date_logged']
            for record in response.data
        ]

        self.assertEqual(
            dates,
            sorted(dates, reverse=True)
        )

    # TEST 11: Order by aircraft serial number
    def test_order_by_aircraft_serial_number(self):
        response = self.client.get(
            self.url,
            {'ordering': 'aircraft_serial_no'}
        )

        self.assertEqual(response.status_code, 200)

        aircraft_numbers = [
            record['aircraft_serial_no']
            for record in response.data
        ]

        self.assertEqual(
            aircraft_numbers,
            sorted(aircraft_numbers)
        )

    # TEST 12: Default ordering is newest first
    def test_default_ordering_is_newest_first(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        dates = [
            record['date_logged']
            for record in response.data
        ]

        self.assertEqual(
            dates,
            sorted(dates, reverse=True)
        )

    # TEST 13: Technician search returns only assigned records
    def test_technician_search_only_returns_assigned_records(self):
        self.client.force_authenticate(
            user=self.technician
        )

        response = self.client.get(
            self.url,
            {'search': 'SEARCH-AIR'}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 3)

        returned_aircraft = {
            record['aircraft_serial_no']
            for record in response.data
        }

        self.assertEqual(
            returned_aircraft,
            {
                'SEARCH-AIR-101',
                'SEARCH-AIR-102',
                'SEARCH-AIR-104'
            }
        )



class MaintenanceRecordSerializerValidationTests(APITestCase):

    def setUp(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()

        # 1. Create Superuser
        self.superuser = User.objects.create_user(
            username='validation_superuser',
            password='TestPass123!'
        )

        Role.objects.create(
            user=self.superuser,
            name='SUPERUSER'
        )

        # 2. Create Technician
        self.technician_user = User.objects.create_user(
            username='validation_technician',
            password='TestPass123!'
        )

        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='VALID001',
            full_name='Validation Technician',
            contact='9876543210'
        )

        # 3. Create Category
        self.category = Category.objects.create(
            name='STRUCTURAL',
            description='Structural maintenance'
        )

        # 4. Create Spare Part
        self.part = Part.objects.create(
            part_number='VALID-SP-001',
            name='Validation Spare Part'
        )

        # 5. Create existing maintenance record
        self.record = MaintenanceRecord.objects.create(
            aircraft_serial_no='VALID-AIR-101',
            defect_description='Hydraulic leakage detected during inspection',
            category=self.category,
            responsible_technician=self.technician,
            status='OPEN'
        )

        # 6. API endpoint
        self.url = reverse('maintenance-record-list')

        # Authenticate as Superuser
        self.client.force_authenticate(
            user=self.superuser
        )

    # Common valid payload for creating records
    def get_valid_payload(self):
        return {
            'aircraft_serial_no': 'VALID-AIR-102',
            'defect_description': (
                'Engine vibration detected during routine inspection'
            ),
            'category': self.category.id,
            'responsible_technician': self.technician.id,
            'status': 'OPEN'
        }

    # TEST 1: Missing aircraft serial number
    def test_missing_aircraft_serial_number(self):
        payload = self.get_valid_payload()
        payload.pop('aircraft_serial_no')

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('aircraft_serial_no', response.data)

    # TEST 2: Missing category
    def test_missing_category(self):
        payload = self.get_valid_payload()
        payload.pop('category')

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('category', response.data)

    # TEST 3: Missing defect description
    def test_missing_defect_description(self):
        payload = self.get_valid_payload()
        payload.pop('defect_description')

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('defect_description', response.data)

    # TEST 4: Defect description shorter than 20 characters
    def test_short_defect_description(self):
        payload = self.get_valid_payload()
        payload['defect_description'] = 'Short description'

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('defect_description', response.data)

    # TEST 5: Invalid maintenance status
    def test_invalid_status(self):
        payload = self.get_valid_payload()
        payload['status'] = 'INVALID_STATUS'

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('status', response.data)

    # TEST 6: Invalid technician ID
    def test_invalid_technician_id(self):
        payload = self.get_valid_payload()
        payload['responsible_technician'] = 999999

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('responsible_technician', response.data)

    # TEST 7: Missing responsible technician
    def test_missing_responsible_technician(self):
        payload = self.get_valid_payload()
        payload.pop('responsible_technician')

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('responsible_technician', response.data)

    # TEST 8: Cannot close record without spare parts
    def test_cannot_close_without_spare_parts(self):
        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record.id}
            ),
            {
                'status': 'CLOSED',
                'date_resolved': '2026-12-27T12:00:00+05:30'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.data)

    # TEST 9: Cannot close record without resolution date
    def test_cannot_close_without_resolution_date(self):

        # Add a spare part first
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record.id}
            ),
            {
                'status': 'CLOSED'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('date_resolved', response.data)

    # TEST 10: Valid partial update
    def test_valid_partial_update(self):
        updated_description = (
            'Hydraulic leakage repaired after detailed inspection'
        )

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record.id}
            ),
            {
                'defect_description': updated_description
            },
            format='json'
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data['defect_description'],
            updated_description
        )

        self.record.refresh_from_db()

        self.assertEqual(
            self.record.defect_description,
            updated_description
        )


class PartCatalogueValidationTests(APITestCase):

    def setUp(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()

        # 1. Create Superuser
        self.superuser = User.objects.create_user(
            username='part_validation_superuser',
            password='TestPass123!'
        )

        Role.objects.create(
            user=self.superuser,
            name='SUPERUSER'
        )

        # 2. Create Admin
        self.admin = User.objects.create_user(
            username='part_validation_admin',
            password='TestPass123!'
        )

        Role.objects.create(
            user=self.admin,
            name='ADMIN'
        )

        # 3. Create Technician
        self.technician_user = User.objects.create_user(
            username='part_validation_technician',
            password='TestPass123!'
        )

        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='PARTVALID001',
            full_name='Part Validation Technician',
            contact='9876543210'
        )

        # 4. Create an existing spare part
        self.part = Part.objects.create(
            part_number='PART-VALID-001',
            name='Existing Aircraft Filter',
            description='Existing spare part'
        )

        # 5. Create category and maintenance record
        self.category = Category.objects.create(
            name='MECHANICAL'
        )

        self.record = MaintenanceRecord.objects.create(
            aircraft_serial_no='PART-AIR-101',
            defect_description='Mechanical inspection required for testing',
            category=self.category,
            responsible_technician=self.technician,
            status='OPEN'
        )

        # 6. API endpoint
        self.url = reverse('part-list')

        self.client.force_authenticate(
            user=self.superuser
        )

    # Common valid payload
    def get_valid_payload(self):
        return {
            'part_number': 'PART-VALID-002',
            'name': 'Aircraft Hydraulic Filter',
            'description': 'Hydraulic system replacement filter'
        }

    # TEST 1: Superuser can create a part
    def test_superuser_can_create_part(self):
        response = self.client.post(
            self.url,
            self.get_valid_payload(),
            format='json'
        )

        self.assertEqual(response.status_code, 201)

        self.assertTrue(
            Part.objects.filter(
                part_number='PART-VALID-002'
            ).exists()
        )

    # TEST 2: Admin can create a part
    def test_admin_can_create_part(self):
        self.client.force_authenticate(
            user=self.admin
        )

        response = self.client.post(
            self.url,
            self.get_valid_payload(),
            format='json'
        )

        self.assertEqual(response.status_code, 201)

    # TEST 3: Duplicate part number is rejected
    def test_duplicate_part_number_rejected(self):
        payload = self.get_valid_payload()
        payload['part_number'] = self.part.part_number

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('part_number', response.data)

    # TEST 4: Missing part number is rejected
    def test_missing_part_number_rejected(self):
        payload = self.get_valid_payload()
        payload.pop('part_number')

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('part_number', response.data)

    # TEST 5: Missing part name is rejected
    def test_missing_part_name_rejected(self):
        payload = self.get_valid_payload()
        payload.pop('name')

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('name', response.data)

    # TEST 6: Part number exceeding maximum length is rejected
    def test_part_number_exceeding_max_length_rejected(self):
        payload = self.get_valid_payload()
        payload['part_number'] = 'P' * 51

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('part_number', response.data)

    # TEST 7: Part name exceeding maximum length is rejected
    def test_part_name_exceeding_max_length_rejected(self):
        payload = self.get_valid_payload()
        payload['name'] = 'N' * 101

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('name', response.data)

    # TEST 8: Blank optional description is accepted
    def test_blank_description_is_accepted(self):
        payload = self.get_valid_payload()
        payload['description'] = ''

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 201)

    # TEST 9: Technician cannot create a part
    def test_technician_cannot_create_part(self):
        self.client.force_authenticate(
            user=self.technician_user
        )

        response = self.client.post(
            self.url,
            self.get_valid_payload(),
            format='json'
        )

        self.assertEqual(response.status_code, 403)

    # TEST 10: Technician cannot update a part
    def test_technician_cannot_update_part(self):
        self.client.force_authenticate(
            user=self.technician_user
        )

        response = self.client.patch(
            reverse(
                'part-detail',
                kwargs={'pk': self.part.id}
            ),
            {'name': 'Updated Filter'},
            format='json'
        )

        self.assertEqual(response.status_code, 403)

    # TEST 11: Technician cannot delete a part
    def test_technician_cannot_delete_part(self):
        self.client.force_authenticate(
            user=self.technician_user
        )

        response = self.client.delete(
            reverse(
                'part-detail',
                kwargs={'pk': self.part.id}
            )
        )

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            Part.objects.filter(
                pk=self.part.id
            ).exists()
        )

    # TEST 12: Part creation generates audit log
    def test_part_creation_generates_audit_log(self):
        response = self.client.post(
            self.url,
            self.get_valid_payload(),
            format='json'
        )

        self.assertEqual(response.status_code, 201)

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.superuser,
                action='CREATE',
                entity='Part'
            ).exists()
        )


class PartsUsageEdgeCaseTests(APITestCase):

    def setUp(self):
        from django.contrib.auth import get_user_model
        User = get_user_model()

        self.admin = User.objects.create_user(
            username='parts_edge_admin',
            password='TestPass123!'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        self.technician_user = User.objects.create_user(
            username='parts_edge_tech',
            password='TestPass123!'
        )
        Role.objects.create(user=self.technician_user, name='TECHNICIAN')

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='PARTEDGE001',
            full_name='Edge Case Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(name='MECHANICAL')

        self.record = MaintenanceRecord.objects.create(
            aircraft_serial_no='EDGE-AIR-101',
            defect_description='Hydraulic system inspection required',
            category=self.category,
            responsible_technician=self.technician,
            status='OPEN'
        )

        self.part = Part.objects.create(
            part_number='EDGE-PART-001',
            name='Hydraulic Filter'
        )

        self.url = reverse(
            'maintenance-record-parts',
            kwargs={'pk': self.record.id}
        )

        self.client.force_authenticate(user=self.admin)

    def get_payload(self):
        return {
            'part': self.part.id,
            'quantity': 2
        }

    def test_valid_quantity_accepted(self):
        response = self.client.post(
            self.url, self.get_payload(), format='json'
        )
        self.assertEqual(response.status_code, 201)

    def test_missing_part_rejected(self):
        payload = self.get_payload()
        payload.pop('part')

        response = self.client.post(
            self.url, payload, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_missing_quantity_rejected(self):
        payload = self.get_payload()
        payload.pop('quantity')

        response = self.client.post(
            self.url, payload, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_invalid_part_id_rejected(self):
        response = self.client.post(
            self.url,
            {'part': 999999, 'quantity': 1},
            format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_zero_quantity_rejected(self):
        response = self.client.post(
            self.url,
            {'part': self.part.id, 'quantity': 0},
            format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_negative_quantity_rejected(self):
        response = self.client.post(
            self.url,
            {'part': self.part.id, 'quantity': -1},
            format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_decimal_quantity_rejected(self):
        response = self.client.post(
            self.url,
            {'part': self.part.id, 'quantity': 1.5},
            format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_duplicate_part_rejected(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        response = self.client.post(
            self.url, self.get_payload(), format='json'
        )

        self.assertEqual(response.status_code, 400)

    def test_closed_record_rejects_part(self):
        self.record.status = 'CLOSED'
        self.record.save()

        response = self.client.post(
            self.url, self.get_payload(), format='json'
        )

        self.assertEqual(response.status_code, 400)

    def test_successful_part_addition_creates_audit_log(self):
        response = self.client.post(
            self.url, self.get_payload(), format='json'
        )

        self.assertEqual(response.status_code, 201)

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.admin,
                action='ADD_PART',
                entity='MaintenanceRecord',
                record_id=self.record.id
            ).exists()
        )

    def test_failed_part_addition_does_not_create_audit_log(self):
        response = self.client.post(
            self.url,
            {'part': self.part.id, 'quantity': 0},
            format='json'
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(
            AuditLog.objects.filter(
                action='ADD_PART',
                entity='MaintenanceRecord',
                record_id=self.record.id
            ).exists()
        )

    def test_technician_can_add_part_to_assigned_record(self):
        self.client.force_authenticate(user=self.technician_user)

        response = self.client.post(
            self.url, self.get_payload(), format='json'
        )

        self.assertEqual(response.status_code, 201)


class MaintenanceRecordLifecycleTests(APITestCase):

    def setUp(self):
        from django.contrib.auth import get_user_model
        User = get_user_model()

        self.admin = User.objects.create_user(
            username='lifecycle_admin',
            password='TestPass123!'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        self.technician_user = User.objects.create_user(
            username='lifecycle_tech',
            password='TestPass123!'
        )
        Role.objects.create(user=self.technician_user, name='TECHNICIAN')

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='LIFECYCLE001',
            full_name='Lifecycle Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(name='MECHANICAL')

        self.part = Part.objects.create(
            part_number='LIFE-PART-001',
            name='Aircraft Hydraulic Filter'
        )

        self.record = MaintenanceRecord.objects.create(
            aircraft_serial_no='LIFE-AIR-101',
            defect_description='Hydraulic leakage inspection required',
            category=self.category,
            responsible_technician=self.technician,
            status='OPEN'
        )

        self.url = reverse(
            'maintenance-record-detail',
            kwargs={'pk': self.record.id}
        )

        self.client.force_authenticate(user=self.admin)

    def test_open_to_in_progress_transition(self):
        response = self.client.patch(
            self.url,
            {'status': 'IN_PROGRESS'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.record.refresh_from_db()
        self.assertEqual(self.record.status, 'IN_PROGRESS')

    def test_in_progress_to_open_transition(self):
        self.record.status = 'IN_PROGRESS'
        self.record.save()

        response = self.client.patch(
            self.url,
            {'status': 'OPEN'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.record.refresh_from_db()
        self.assertEqual(self.record.status, 'OPEN')

    def test_closing_without_parts_is_rejected(self):
        response = self.client.patch(
            self.url,
            {
                'status': 'CLOSED',
                'date_resolved': '2026-12-27'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 400)

        self.record.refresh_from_db()
        self.assertEqual(self.record.status, 'OPEN')

    def test_closing_without_resolution_date_is_rejected(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        response = self.client.patch(
            self.url,
            {'status': 'CLOSED'},
            format='json'
        )

        self.assertEqual(response.status_code, 400)

        self.record.refresh_from_db()
        self.assertEqual(self.record.status, 'OPEN')

    def test_successful_in_progress_to_closed_transition(self):
        self.record.status = 'IN_PROGRESS'
        self.record.save()

        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        response = self.client.patch(
            self.url,
            {
                'status': 'CLOSED',
                'date_resolved': '2026-12-27'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.record.refresh_from_db()
        self.assertEqual(self.record.status, 'CLOSED')

    def test_closed_record_can_be_reopened_current_behaviour(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        self.record.status = 'CLOSED'
        self.record.date_resolved = '2026-12-27'
        self.record.save()

        response = self.client.patch(
            self.url,
            {'status': 'OPEN'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.record.refresh_from_db()
        self.assertEqual(self.record.status, 'OPEN')

    def test_closed_record_can_be_updated_current_behaviour(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        self.record.status = 'CLOSED'
        self.record.date_resolved = '2026-12-27'
        self.record.save()

        response = self.client.patch(
            self.url,
            {'defect_description': 'Updated hydraulic inspection description'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.record.refresh_from_db()
        self.assertEqual(
            self.record.defect_description,
            'Updated hydraulic inspection description'
        )

    def test_invalid_status_rejected(self):
        response = self.client.patch(
            self.url,
            {'status': 'PENDING'},
            format='json'
        )

        self.assertEqual(response.status_code, 400)

        self.record.refresh_from_db()
        self.assertEqual(self.record.status, 'OPEN')

    def test_closed_record_keeps_parts_used(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=2
        )

        self.record.status = 'CLOSED'
        self.record.date_resolved = '2026-12-27'
        self.record.save()

        response = self.client.get(
            reverse(
                'maintenance-record-parts',
                kwargs={'pk': self.record.id}
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['quantity'], 2)

    def test_successful_status_update_creates_audit_log(self):
        response = self.client.patch(
            self.url,
            {'status': 'IN_PROGRESS'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.admin,
                action='UPDATE',
                entity='MaintenanceRecord',
                record_id=self.record.id
            ).exists()
        )

    def test_technician_can_update_assigned_record_status(self):
        self.client.force_authenticate(user=self.technician_user)

        response = self.client.patch(
            self.url,
            {'status': 'IN_PROGRESS'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

    def test_technician_cannot_change_status_of_unassigned_record(self):
        other_user = User.objects.create_user(
            username='lifecycle_other_tech',
            password='TestPass123!'
        )
        Role.objects.create(user=other_user, name='TECHNICIAN')

        other_technician = Technician.objects.create(
            user=other_user,
            employee_id='LIFECYCLE002',
            full_name='Other Technician',
            contact='9876543211'
        )

        other_record = MaintenanceRecord.objects.create(
            aircraft_serial_no='LIFE-AIR-102',
            defect_description='Landing gear inspection required',
            category=self.category,
            responsible_technician=other_technician,
            status='OPEN'
        )

        self.client.force_authenticate(user=self.technician_user)

        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': other_record.id}
            ),
            {'status': 'IN_PROGRESS'},
            format='json'
        )

        self.assertEqual(response.status_code, 404)


from django.db.models.deletion import ProtectedError


class FinalIntegrityAndAuditTests(APITestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            username='final_integrity_admin',
            password='TestPass123!'
        )
        Role.objects.create(user=self.admin, name='ADMIN')

        self.technician_user = User.objects.create_user(
            username='final_integrity_tech',
            password='TestPass123!'
        )
        Role.objects.create(
            user=self.technician_user,
            name='TECHNICIAN'
        )

        self.technician = Technician.objects.create(
            user=self.technician_user,
            employee_id='FINAL001',
            full_name='Final Integrity Technician',
            contact='9876543210'
        )

        self.category = Category.objects.create(
            name='MECHANICAL'
        )

        self.part = Part.objects.create(
            part_number='FINAL-PART-001',
            name='Final Test Filter'
        )

        self.record = MaintenanceRecord.objects.create(
            aircraft_serial_no='FINAL-AIR-101',
            defect_description='Hydraulic system inspection required',
            category=self.category,
            responsible_technician=self.technician,
            status='OPEN'
        )

        self.client.force_authenticate(user=self.admin)

    def test_audit_log_records_correct_user(self):
        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record.id}
            ),
            {'status': 'IN_PROGRESS'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        log = AuditLog.objects.get(
            action='UPDATE',
            entity='MaintenanceRecord',
            record_id=self.record.id
        )

        self.assertEqual(log.user, self.admin)

    def test_audit_log_stores_correct_record_details(self):
        response = self.client.patch(
            reverse(
                'maintenance-record-detail',
                kwargs={'pk': self.record.id}
            ),
            {'status': 'IN_PROGRESS'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        log = AuditLog.objects.get(
            action='UPDATE',
            entity='MaintenanceRecord',
            record_id=self.record.id
        )

        self.assertEqual(
            log.details['aircraft_serial_no'],
            'FINAL-AIR-101'
        )
        self.assertEqual(log.details['status'], 'IN_PROGRESS')

    def test_audit_log_cannot_be_updated(self):
        log = AuditLog.objects.create(
            user=self.admin,
            action='CREATE',
            entity='MaintenanceRecord',
            record_id=self.record.id,
            details={'test': 'original'}
        )

        response = self.client.patch(
            reverse('audit-log-detail', kwargs={'pk': log.id}),
            {'details': {'test': 'modified'}},
            format='json'
        )

        self.assertEqual(response.status_code, 405)

        log.refresh_from_db()
        self.assertEqual(log.details, {'test': 'original'})

    def test_audit_log_cannot_be_deleted(self):
        log = AuditLog.objects.create(
            user=self.admin,
            action='CREATE',
            entity='MaintenanceRecord',
            record_id=self.record.id,
            details={}
        )

        response = self.client.delete(
            reverse('audit-log-detail', kwargs={'pk': log.id})
        )

        self.assertEqual(response.status_code, 405)
        self.assertTrue(AuditLog.objects.filter(pk=log.id).exists())

    def test_part_update_creates_audit_log(self):
        response = self.client.patch(
            reverse('part-detail', kwargs={'pk': self.part.id}),
            {'name': 'Updated Final Filter'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.admin,
                action='UPDATE',
                entity='Part',
                record_id=self.part.id
            ).exists()
        )

    def test_unused_part_can_be_deleted_with_audit_log(self):
        response = self.client.delete(
            reverse('part-detail', kwargs={'pk': self.part.id})
        )

        self.assertEqual(response.status_code, 204)

        self.assertFalse(
            Part.objects.filter(pk=self.part.id).exists()
        )

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.admin,
                action='DELETE',
                entity='Part',
                record_id=self.part.id
            ).exists()
        )

    def test_used_part_cannot_be_deleted(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=2
        )

        response = self.client.delete(
            reverse('part-detail', kwargs={'pk': self.part.id})
        )

        self.assertEqual(response.status_code, 400)

        self.assertTrue(
            Part.objects.filter(pk=self.part.id).exists()
        )

    def test_failed_part_deletion_does_not_create_delete_audit(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        response = self.client.delete(
            reverse('part-detail', kwargs={'pk': self.part.id})
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(
            AuditLog.objects.filter(
                action='DELETE',
                entity='Part',
                record_id=self.part.id
            ).exists()
        )

    def test_database_rejects_duplicate_part_usage(self):
        PartsUsed.objects.create(
            maintenance_record=self.record,
            part=self.part,
            quantity=1
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PartsUsed.objects.create(
                    maintenance_record=self.record,
                    part=self.part,
                    quantity=2
                )

    def test_category_deletion_is_protected(self):
        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.category.delete()

        self.assertTrue(
            Category.objects.filter(pk=self.category.id).exists()
        )

    def test_technician_deletion_is_protected(self):
        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.technician.delete()

        self.assertTrue(
            Technician.objects.filter(pk=self.technician.id).exists()
        )

    def test_database_allows_only_one_superuser_role(self):
        first_superuser = User.objects.create_user(
            username='final_superuser_one',
            password='TestPass123!'
        )

        second_superuser = User.objects.create_user(
            username='final_superuser_two',
            password='TestPass123!'
        )

        Role.objects.create(
            user=first_superuser,
            name='SUPERUSER'
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Role.objects.create(
                    user=second_superuser,
                    name='SUPERUSER'
                )

        self.assertFalse(
            Role.objects.filter(user=second_superuser).exists()
        )
