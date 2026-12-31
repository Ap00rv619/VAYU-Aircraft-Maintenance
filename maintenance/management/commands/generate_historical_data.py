
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from maintenance.models import (
    MaintenanceRecord,
    Technician,
    Category,
    Part,
    PartsUsed
)


# Generates historical aircraft maintenance records for demonstration.
class Command(BaseCommand):

    help = 'Generate historical aircraft maintenance data'

    # Target total number of maintenance records in the database.
    TARGET_RECORDS = 100

    # Aircraft available in the demonstration squadron.
    AIRCRAFT = [
        'AIR-102', 'AIR-103', 'AIR-104',
        'AIR-105', 'AIR-106', 'AIR-107',
        'AIR-108', 'AIR-109', 'AIR-110',
        'AIR-111', 'AIR-112', 'AIR-113',
        'AIR-114', 'AIR-115',
    ]

    # Sample realistic aircraft maintenance defects.
    DEFECTS = [
        'Hydraulic pressure dropping below the specified operating range.',
        'Aircraft engine temperature exceeding normal operating limits.',
        'Navigation display showing intermittent signal interruptions.',
        'Landing gear warning indicator malfunction during system checks.',
        'Fuel system pressure reading inconsistent with normal parameters.',
        'Aircraft electrical power supply showing intermittent fluctuations.',
        'Structural inspection identified cracks near the access panel.',
        'Avionics communication system experiencing signal interruptions.',
        'Brake assembly showing abnormal wear during routine inspection.',
        'Cooling system showing reduced airflow during ground operations.',
    ]

    # Generate a random historical date within the last 6 months.
    def generate_historical_date(self):

        today = timezone.now()
        days_ago = random.randint(1, 180)

        return today - timedelta(days=days_ago)

    @transaction.atomic
    def handle(self, *args, **options):

        self.stdout.write(
            self.style.SUCCESS('Historical data generation started.')
        )

        # Calculate how many records are needed to reach 100.
        current_count = MaintenanceRecord.objects.count()

        records_to_create = max(
            0,
            self.TARGET_RECORDS - current_count
        )

        if records_to_create == 0:
            self.stdout.write(
                self.style.WARNING(
                    f'Database already contains {current_count} records. '
                    'No additional records required.'
                )
            )
            return

        # Retrieve existing categories, technicians and spare parts.
        categories = list(Category.objects.all())
        technicians = list(Technician.objects.all())
        parts = list(Part.objects.all())

        # Ensure the database has sufficient supporting data.
        if not categories or not technicians or not parts:
            self.stdout.write(
                self.style.ERROR(
                    'Please add categories, technicians and parts first.'
                )
            )
            return

        # Count existing active records for each generated aircraft.
        active_counts = {}

        for aircraft in self.AIRCRAFT:
            active_counts[aircraft] = MaintenanceRecord.objects.filter(
                aircraft_serial_no=aircraft,
                status__in=['OPEN', 'IN_PROGRESS']
            ).count()

        created_count = 0

        # Generate only the number of records required.
        for i in range(records_to_create):

            # Choose the final maintenance status.
            # CLOSED records are more frequent to respect active limits.
            final_status = random.choices(
                ['OPEN', 'IN_PROGRESS', 'CLOSED'],
                weights=[1, 1, 8],
                k=1
            )[0]

            # Find aircraft that can accept another active record.
            available_aircraft = [
                aircraft for aircraft in self.AIRCRAFT
                if active_counts[aircraft] < 3
            ]

            # If no aircraft can accept active records, create CLOSED.
            if final_status != 'CLOSED' and not available_aircraft:
                final_status = 'CLOSED'

            # CLOSED records do not count towards the active-record limit.
            if final_status == 'CLOSED':
                aircraft = random.choice(self.AIRCRAFT)
            else:
                aircraft = random.choice(available_aircraft)

            category = random.choice(categories)
            technician = random.choice(technicians)
            historical_date = self.generate_historical_date()

            # Create the record initially as OPEN.
            record = MaintenanceRecord.objects.create(
                aircraft_serial_no=aircraft,
                defect_description=random.choice(self.DEFECTS),
                category=category,
                responsible_technician=technician,
                status='OPEN'
            )

            # Replace the automatically assigned date with a historical date.
            record.date_logged = historical_date
            record.save(update_fields=['date_logged'])

            if final_status == 'CLOSED':

                # Closed records must have at least one spare part.
                part = random.choice(parts)

                PartsUsed.objects.create(
                    maintenance_record=record,
                    part=part,
                    quantity=random.randint(1, 3)
                )

                # Set resolution date after logging, never in the future.
                days_since_logged = (
                    timezone.now() - historical_date
                ).days

                resolution_days = random.randint(
                    1,
                    min(10, days_since_logged)
                )

                record.status = 'CLOSED'
                record.date_resolved = historical_date + timedelta(
                    days=resolution_days
                )

                record.save(update_fields=[
                    'status',
                    'date_resolved'
                ])

            elif final_status == 'IN_PROGRESS':

                record.status = 'IN_PROGRESS'
                record.save(update_fields=['status'])

                active_counts[aircraft] += 1

            else:

                # The record remains OPEN.
                active_counts[aircraft] += 1

            created_count += 1

        # Display final generation summary.
        final_count = MaintenanceRecord.objects.count()

        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully created {created_count} records.'
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                f'Total maintenance records in database: {final_count}'
            )
        )
