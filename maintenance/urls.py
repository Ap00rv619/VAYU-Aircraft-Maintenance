from rest_framework.routers import DefaultRouter, path
from .views import MaintenanceRecordViewSet, PartViewSet, ReactivateAdminAPIView
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from .views import UserCreateAPIView
from .views import RevokeAdminAPIView
from .views import AuditLogViewSet
from .views import DashboardSummaryAPIView
from .views import AircraftStatisticsAPIView
from .views import CategoryStatisticsAPIView
from .views import OverdueStatisticsAPIView
from .views import SparePartsStatisticsAPIView
from .views import MonthlyMaintenanceStatisticsAPIView
from .views import MonthlyMaintenanceCSVReportAPIView
from .views import MonthlyMaintenancePDFReportAPIView
from .views import ReplicationStatusAPIView
from .views import CategoryListAPIView, TechnicianListAPIView
from .views import AdminListAPIView
from .views import CurrentUserAPIView
from .views import (
    DeactivateTechnicianAPIView,
    ReactivateTechnicianAPIView
)

router = DefaultRouter()

router.register(r'maintenance-records',MaintenanceRecordViewSet,basename='maintenance-record')

router.register(r'parts',PartViewSet,basename='part')

router.register(r'audit-logs', AuditLogViewSet, basename='audit-log')

urlpatterns = router.urls

urlpatterns = [
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('users/create/', UserCreateAPIView.as_view(), name='user-create'),
    path('users/<int:user_id>/revoke-admin/',RevokeAdminAPIView.as_view(),name='revoke-admin'),
    path('users/<int:user_id>/reactivate-admin/',ReactivateAdminAPIView.as_view(),name='reactivate-admin'),
    path('dashboard/summary/',DashboardSummaryAPIView.as_view(),name='dashboard-summary'),
    path('dashboard/aircraft-statistics/',AircraftStatisticsAPIView.as_view(),name='aircraft-statistics'),
    path('dashboard/category-statistics/',CategoryStatisticsAPIView.as_view(),name='category-statistics'),
    path('dashboard/overdue-statistics/',OverdueStatisticsAPIView.as_view(),name='overdue-statistics'),
    path('dashboard/spare-parts-statistics/',SparePartsStatisticsAPIView.as_view(),name='spare-parts-statistics'),
    path('dashboard/monthly-statistics/',MonthlyMaintenanceStatisticsAPIView.as_view(),name='monthly-statistics'),
    path('reports/monthly/csv/',MonthlyMaintenanceCSVReportAPIView.as_view(),name='monthly-maintenance-csv'),
    path('reports/monthly/pdf/',MonthlyMaintenancePDFReportAPIView.as_view(),name='monthly-maintenance-pdf'),
    path('replication-status/', ReplicationStatusAPIView.as_view(), name='replication-status'),
    path('categories/', CategoryListAPIView.as_view(), name='category-list'),
    path('technicians/', TechnicianListAPIView.as_view(), name='technician-list'),
    path('users/admins/',AdminListAPIView.as_view(),name='admin-list'),
    path('users/me/',CurrentUserAPIView.as_view(),name='current-user'),
    path('users/<int:user_id>/deactivate-technician/',DeactivateTechnicianAPIView.as_view(),name='deactivate-technician'),
    path('users/<int:user_id>/reactivate-technician/',ReactivateTechnicianAPIView.as_view(),name='reactivate-technician'),
    
]

urlpatterns += router.urls
