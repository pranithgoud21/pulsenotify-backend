from django.urls import path
from .views import (
    RegisterView, LoginView,
    AlertListCreateView, AlertDeleteView,
    get_flight_price, AdminSummaryView,
)

urlpatterns = [
    path('auth/register/', RegisterView.as_view()),
    path('auth/login/', LoginView.as_view()),
    path('alerts/', AlertListCreateView.as_view()),
    path('alerts/<int:id>/', AlertDeleteView.as_view()),
    path('flights/price/', get_flight_price),
    path('admin/summary/', AdminSummaryView.as_view()),
]
