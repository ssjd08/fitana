from rest_framework.views import APIView # type: ignore
from rest_framework.response import Response # type: ignore
from rest_framework import status, permissions # type: ignore

from drf_yasg.utils import swagger_auto_schema # type: ignore
from drf_yasg import openapi # type: ignore

from rest_framework_simplejwt.tokens import RefreshToken # type: ignore
from rest_framework_simplejwt.exceptions import TokenError # type: ignore

from django.contrib.auth import get_user_model

from .serializers import (
    UserSerializer,
    SendOTPSerializer,
    VerifyOTPSerializer
)

User = get_user_model()


class SendOTPView(APIView):
    """
    Send OTP to phone number for verification
    """
    permission_classes = [permissions.AllowAny]
    
    @swagger_auto_schema(
        request_body=SendOTPSerializer,
        responses={
            200: openapi.Response(
                description="OTP sent successfully",
                examples={
                    "application/json": {
                        "detail": "OTP sent successfully",
                        "session_id": "123e4567-e89b-12d3-a456-426614174000"
                    }
                }
            ),
            400: "Invalid phone number format"
        },
        operation_description="Send OTP code to the provided phone number"
    )
    
    
    def post(self, request):
        serializer = SendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        return Response(result, status=status.HTTP_200_OK)


class VerifyOTPView(APIView):
    """
    Verify OTP and login/register user
    """
    permission_classes = [permissions.AllowAny]
    @swagger_auto_schema(
        request_body=VerifyOTPSerializer,
        responses={
            200: openapi.Response(
                description="OTP verified successfully",
                examples={
                    "application/json": {
                    "is_new": False,
                    "next_step": "dashboard",
                    "refresh": "JWT_REFRESH_TOKEN",
                    "access": "JWT_ACCESS_TOKEN",
                    "user": {
                        "id": 1,
                        "phone": "09123456789",
                        "first_name": "John",
                        "last_name": "Doe"
                    }
                },
                "application/json":{
                    "is_new": True,
                    "next_step": "complete_registration",
                    "registration_session_id": "123e4567-e89b-12d3-a456-426614174000",
                    "detail": "Phone verified successfully. Please complete your registration."
                }
                }
            ),
            400: "Invalid OTP or validation errors"
        },
        operation_description="Verify OTP code and authenticate/register user"
    )
    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save() 
        
        # case 1: existing user:
        if not result['is_new']:
            user = result['user']
            
            # Generate JWT token
            refresh = RefreshToken.for_user(user)
            
            # Serialize user information
            user_serializer = UserSerializer(user)
            
            return Response({
                "is_new" : False,
                "next_step" : "dashboard",
                "refresh" : str(refresh),
                "access"  : str(refresh.access_token) ,
                "user" : user_serializer.data              
            }, status=status.HTTP_200_OK)
            
        # Case 2 : New User
        return Response({
            "is_new" : True,
            "next_step": "complete_registration",
            "registration_session_id" : result ['registration_session_id'],
            "detail": (
                "Phone verified successfully. "
                "Please complete your registration."
            )
        }, status=status.HTTP_200_OK)
            
class MeView(APIView):
    """
    Get and update current user profile
    """
    permission_classes = [permissions.IsAuthenticated]
    
    @swagger_auto_schema(
        responses={
            200: UserSerializer,
            401: "Authentication required"
        },
        operation_description="Get current user profile"
    )
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @swagger_auto_schema(
        request_body=UserSerializer,
        responses={
            200: UserSerializer,
            400: "Validation errors",
            401: "Authentication required"
        },
        operation_description="Update current user profile"
    )
    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """
    Logout user by blacklisting refresh token.
    """

    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'refresh': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='User refresh token'
                )
            },
            required=['refresh']
        ),
        responses={
            200: "Successfully logged out",
            400: "Invalid or expired token",
            401: "Authentication credentials were not provided"
        },
        operation_description="Logout user by blacklisting refresh token"
    )
    def post(self, request):

        refresh_token = request.data.get('refresh')

        if not refresh_token:
            return Response(
                {"error": "Refresh token is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            token = RefreshToken(refresh_token)

            # Ensure the refresh token belongs to the authenticated user
            if str(token['user_id']) != str(request.user.id):
                return Response(
                    {"error": "You cannot logout another user's session"},
                    status=status.HTTP_403_FORBIDDEN
                )

            token.blacklist()

            return Response(
                {"detail": "Successfully logged out"},
                status=status.HTTP_200_OK
            )

        except TokenError:
            return Response(
                {"error": "Invalid or expired token"},
                status=status.HTTP_400_BAD_REQUEST
            )