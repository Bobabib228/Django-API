from rest_framework import generics
from rest_framework.permissions import AllowAny

from users.models import Payment, User
from users.serializers import PaymentSerializer, UserRegistrationSerializer, UserSerializer


class UserRegistrationAPIView(generics.CreateAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = UserRegistrationSerializer


class UserQuerysetMixin:
    queryset = User.objects.order_by("pk")
    serializer_class = UserSerializer

    def get_queryset(self):
        users = self.queryset.all()
        if getattr(self, "swagger_fake_view", False):
            return users.none()
        if self.request.user.is_staff:
            return users
        return users.filter(pk=self.request.user.pk)


class UserListAPIView(UserQuerysetMixin, generics.ListAPIView):
    pass


class UserDetailAPIView(UserQuerysetMixin, generics.RetrieveUpdateDestroyAPIView):
    pass


class PaymentListAPIView(generics.ListAPIView):
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer

    filterset_fields = (
        "paid_course",
        "paid_lesson",
        "payment_method",
    )

    ordering_fields = ("payment_date",)
    ordering = ("-payment_date",)
