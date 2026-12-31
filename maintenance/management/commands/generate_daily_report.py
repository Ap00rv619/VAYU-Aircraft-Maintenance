import csv
from pathlib import Path
from django.core.management.base import BaseCommand
from django.utils import timezone
from maintenance.models import MaintenanceRecord
from maintenance.views import get_overdue_records


# Generates a daily aircraft maintenance report in CSV format.
# Retrieves maintenance records and calculates status-wise statistics.
# Saves the generated report in the project's reports directory.
# Can be automated using Linux Cron Jobs.
class Command(BaseCommand):

    help = 'Generate daily aircraft maintenance report'
    def handle(self, *args, **kwargs):
        self.stdout.write('Generating daily aircraft maintenance report...')

        # Retrieve all maintenance records.
        records = MaintenanceRecord.objects.all()

        # Calculate maintenance statistics.
        total_records = records.count()
        open_records = records.filter(status='OPEN').count()
        in_progress_records = records.filter(status='IN_PROGRESS').count()
        closed_records = records.filter(status='CLOSED').count()

        # Retrieve overdue maintenance records.
        overdue_records = get_overdue_records().count()

        # Create reports directory if it does not exist.
        reports_dir = Path('reports')
        reports_dir.mkdir(exist_ok=True)

        # Generate a filename using the current date.
        report_date = timezone.localdate()
        file_name = f"daily_report_{report_date}.csv"
        file_path = reports_dir / file_name

        # Open the CSV file in write mode.
        with file_path.open('w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            # Write the report title and generation date.
            writer.writerow(['Aircraft Maintenance Daily Report'])
            writer.writerow(['Report Date', report_date])
            writer.writerow([])
            # Write maintenance status statistics.
            writer.writerow(['Maintenance Statistics'])
            writer.writerow(['Total Records', total_records])
            writer.writerow(['Open Records', open_records])
            writer.writerow(['In Progress Records', in_progress_records])
            writer.writerow(['Closed Records', closed_records])
            writer.writerow(['Overdue Records', overdue_records])
            writer.writerow([])
            # Write individual maintenance record details.
            writer.writerow(['Maintenance Records'])
            writer.writerow([
                'Aircraft Serial Number',
                'Defect Description',
                'Date Logged',
                'Status',
                'Responsible Technician'
            ])
            # Write each maintenance record as a separate CSV row.
            for record in records:
                technician = (
                    record.responsible_technician.full_name
                    if record.responsible_technician
                    else 'Not Assigned'
                )

                writer.writerow([
                    record.aircraft_serial_no,
                    record.defect_description,
                    record.date_logged.strftime('%Y-%m-%d %H:%M'),
                    record.status,
                    technician
                ])
        # Display the generated report location.
        self.stdout.write(self.style.SUCCESS(f'Daily report generated: {file_path}'))