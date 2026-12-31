
from django.db import models
from django.conf import settings
from django.core.validators import MinLengthValidator, MinValueValidator
from django.core.exceptions import ValidationError


# 1. ROLE MODEL
class Role(models.Model):

    ROLE_CHOICES = [
        ('SUPERUSER', 'Super User'),
        ('ADMIN', 'Administrator'),
        ('TECHNICIAN', 'Technician'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='user_role'
    )

    name = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES
    )

    # Restricing one SUPERUSER role in the system 
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['name'],
                condition=models.Q(name='SUPERUSER'),
                name='only_one_superuser_role'
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.name}"


# 2. TECHNICIAN MODEL
class Technician(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    employee_id = models.CharField(
        max_length=30,
        unique=True
    )

    full_name = models.CharField(max_length=100)

    contact = models.CharField(
        max_length=15,
        blank=False,
        null=False
    )

    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(contact=''),
                name='technician_contact_not_empty'
            )
        ]

    def clean(self):
        if not self.contact or not self.contact.strip():
            raise ValidationError({
                'contact': 'Contact number cannot be empty.'
            })

    def __str__(self):
        return f"{self.employee_id} - {self.full_name}"


# 3. CATEGORY MODEL
class Category(models.Model):
    # super user should create new category
    CATEGORY_CHOICES = [
        ('STRUCTURAL', 'Structural'),
        ('AVIONIC', 'Avionic'),
        ('MECHANICAL', 'Mechanical'),
        ('OTHER', 'Other'),
    ]

    name = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        unique=True
    )

    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


# 4. PART MODEL
class Part(models.Model):

    part_number = models.CharField(
        max_length=50,
        unique=True
    )

    name = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.part_number} - {self.name}"


# 5. MAINTENANCE RECORD MODEL
class MaintenanceRecord(models.Model):

    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('IN_PROGRESS', 'In-Progress'),
        ('PENDING_APPROVAL', 'Pending Approval'),
        ('CLOSED', 'Closed'),
    ]

    aircraft_serial_no = models.CharField(
        max_length=50,
        db_index=True
    )

    defect_description = models.TextField(
        validators=[MinLengthValidator(20)]
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='maintenance_records'
    )

    date_logged = models.DateTimeField(auto_now_add=True)

    date_resolved = models.DateTimeField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='OPEN'
    )

    responsible_technician = models.ForeignKey(
        Technician,
        on_delete=models.PROTECT,
        related_name='maintenance_records'
    )

    parts_used = models.ManyToManyField(
        Part,
        through='PartsUsed',
        related_name='maintenance_records'
    )

    # Technician sign-off details
    technician_signed_off_by = models.ForeignKey(
        Technician,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='signed_off_records'
    )

    technician_signed_off_at = models.DateTimeField(
        null=True,
        blank=True
    )

    technician_signoff_notes = models.TextField(
        blank=True
    )

    # Administrator review details
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_maintenance_records'
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    review_comments = models.TextField(
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.aircraft_serial_no} - {self.status}"


# 6. PARTS USED MODEL (JUNCTION TABLE)
class PartsUsed(models.Model):

    maintenance_record = models.ForeignKey(
        MaintenanceRecord,
        on_delete=models.CASCADE,
        related_name='part_entries'
    )

    part = models.ForeignKey(
        Part,
        on_delete=models.PROTECT,
        related_name='usage_entries'
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    used_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['maintenance_record', 'part'],
                name='unique_part_per_maintenance_record'
            )
        ]

    def __str__(self):
        return f"{self.part.name} - Qty: {self.quantity}"


# 7. AUDIT LOG MODEL
class AuditLog(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    action = models.CharField(max_length=100)
    entity = models.CharField(max_length=100)
    record_id = models.PositiveIntegerField()
    details = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.action} - {self.entity} - {self.timestamp}"
