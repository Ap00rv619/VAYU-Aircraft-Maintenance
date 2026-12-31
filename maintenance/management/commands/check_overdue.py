from django.core.management.base import BaseCommand
from maintenance.views import get_overdue_records
import logging
logger = logging.getLogger(__name__)

# Checks for OPEN maintenance records older than 7 days.
# Displays overdue record details and total count.
# Logs execution for monitoring.
# Can be automated using Linux Cron Jobs.
class Command(BaseCommand):

    help = 'Check overdue maintenance records'
    def handle(self, *args, **kwargs):
        overdue_records = get_overdue_records()
        logger.info(f"Overdue maintenance check completed. "f"Total overdue records: {overdue_records.count()}")
        self.stdout.write(f"Total overdue maintenance records: {overdue_records.count()}")
        for record in overdue_records:
            self.stdout.write(f"Aircraft: {record.aircraft_serial_no} | "f"Defect: {record.defect_description}")