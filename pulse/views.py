import random
from django.http import JsonResponse
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.db.models import Count, Q
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.generics import ListCreateAPIView, get_object_or_404
from rest_framework_simplejwt.tokens import RefreshToken
from .models import UserProfile, PriceAlert, NotificationLog
from .permissions import IsAdminUser


class RegisterView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        email = request.data.get('email')

        if not username or not password:
            return Response(
                {"error": "username and password are required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(username=username).exists():
            return Response(
                {"error": "username already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = User.objects.create_user(
            username=username,
            password=password,
            email=email
        )

        profile = UserProfile.objects.get(user=user)
        refresh = RefreshToken.for_user(user)

        return Response({
            "username": user.username,
            "access": str(refresh.access_token),
            "role": profile.role,
        }, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        user = authenticate(username=username, password=password)

        if user is None:
            return Response(
                {"error": "invalid credentials"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        refresh = RefreshToken.for_user(user)

        return Response({
            "access": str(refresh.access_token),
        }, status=status.HTTP_200_OK)


# ---- FIXED: now a real ListCreateAPIView with an actual get_queryset() ----
class AlertListCreateView(ListCreateAPIView):

    def get_queryset(self):
        return PriceAlert.objects.filter(user=self.request.user)

    def get(self, request, *args, **kwargs):
        alerts = self.get_queryset()
        data = [
            {
                "id": a.id,
                "origin": a.origin,
                "destination": a.destination,
                "threshold_price": str(a.threshold_price),
                "status": a.status,
            }
            for a in alerts
        ]
        return Response(data, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        origin = request.data.get('origin')
        destination = request.data.get('destination')
        threshold_price = request.data.get('threshold_price')

        if not origin or not destination or not threshold_price:
            return Response(
                {"error": "origin, destination, and threshold_price are required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        alert = PriceAlert.objects.create(
            user=request.user,
            origin=origin,
            destination=destination,
            threshold_price=threshold_price
        )

        return Response({
            "id": alert.id,
            "origin": alert.origin,
            "destination": alert.destination,
            "threshold_price": str(alert.threshold_price),
            "status": alert.status,
        }, status=status.HTTP_201_CREATED)


class AlertDeleteView(APIView):
    def delete(self, request, id):
        alert = get_object_or_404(PriceAlert, id=id)

        if alert.user != request.user:
            return Response(status=status.HTTP_404_NOT_FOUND)

        alert.status = PriceAlert.Status.INACTIVE
        alert.save()

        return Response({"status": "inactive"}, status=status.HTTP_200_OK)


class AdminSummaryView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        totals = PriceAlert.objects.aggregate(
            total_alerts=Count('id'),
            active_alerts=Count('id', filter=Q(status=PriceAlert.Status.ACTIVE)),
            triggered_alerts=Count('id', filter=Q(status=PriceAlert.Status.TRIGGERED)),
        )

        total_notifications = NotificationLog.objects.aggregate(
            total=Count('id')
        )['total']

        top_routes = (
            PriceAlert.objects.values('origin', 'destination')
            .annotate(alert_count=Count('id'))
            .order_by('-alert_count')[:5]
        )

        top_routes_data = [
            {
                "route": f"{r['origin']}-{r['destination']}",
                "alert_count": r['alert_count'],
            }
            for r in top_routes
        ]

        return Response({
            "total_alerts": totals['total_alerts'],
            "active_alerts": totals['active_alerts'],
            "triggered_alerts": totals['triggered_alerts'],
            "total_notifications": total_notifications,
            "top_routes": top_routes_data,
        }, status=status.HTTP_200_OK)


# ---- Mock flight price feed (plain Django view, no auth) ----

MOCK_PRICES = {
    'DEL-BOM': (3000, 7000),
    'BLR-HYD': (1500, 4000),
    'DEL-BLR': (4000, 9000),
    'BOM-GOA': (2000, 5000),
}


def get_flight_price(request):
    route = request.GET.get('route', '')
    price_range = MOCK_PRICES.get(route)

    if not price_range:
        return JsonResponse({'error': 'Route not found'}, status=404)

    price = random.randint(*price_range)
    return JsonResponse({'route': route, 'price': price})