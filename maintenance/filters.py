
import django_filters
from .models import MaintenanceRecord


# Custom class used to fetch records between two dates
class MaintenanceRecordFilter(django_filters.FilterSet):

    date_logged_after = django_filters.DateFilter(
        field_name='date_logged',
        lookup_expr='date__gte'
    )

    date_logged_before = django_filters.DateFilter(
        field_name='date_logged',
        lookup_expr='date__lte'
    )

    class Meta:
        model = MaintenanceRecord
        fields = [
            'status',
            'category',
            'responsible_technician',
        ]
