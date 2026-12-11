import re
import secrets
from typing import Dict, Any

from django.contrib.auth.hashers import make_password, check_password
from django.db import transaction
from django.core.cache import cache
from django.utils import timezone

from rest_framework import serializers # type: ignore

from .models import PhoneOTP, User

class UserSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'email',
                  'phone', 'phone_verified', 'birth_date', 'membership']
        read_only_fields = ['id', 'phone', 'phone_verified','membership']


class SendOTPSerializer(serializers.Serializer):

    phone = serializers.CharField(
        max_length=16,
        min_length=10,
        help_text="Iranian mobile number"
    )

    def validate_phone(self, value):

        phone = re.sub(r'[\s()-]', '', value)

        if phone.startswith('+98'):
            phone = '0' + phone[3:]

        elif phone.startswith('0098'):
            phone = '0' + phone[4:]

        elif phone.startswith('98'):
            phone = '0' + phone[2:]

        if not re.fullmatch(r'09\d{9}', phone):
            raise serializers.ValidationError(
                "Phone number must be in format 09XXXXXXXXX"
            )

        return phone

    def create(self, validated_data):

        phone = validated_data['phone']

        # Rate limiting: maximum 3 requests per hour
        cache_key = f"otp_requests_{phone}"
        requests = cache.get(cache_key, 0)

        if requests >= 3:
            raise serializers.ValidationError(
                "Too many OTP requests. Please try again later."
            )

        cache.set(cache_key, requests + 1, timeout=3600)

        # Invalidate previous unused OTPs
        PhoneOTP.objects.filter(
            phone=phone,
            is_used=False
        ).delete()

        # Generate six-digit OTP
        code = ''.join(
            str(secrets.randbelow(10))
            for _ in range(6)
        )

        # Store hashed OTP
        otp = PhoneOTP.objects.create(
            phone=phone,
            code=make_password(code)
        )

        # Development-only manual testing
        print(f"OTP for {phone}: {code}")

        return {
            'detail': 'OTP sent successfully',
            'session_id': str(otp.session_id)
        }




class VerifyOTPSerializer(serializers.Serializer):

    phone = serializers.CharField(max_length=11)

    code = serializers.RegexField(
        regex=r'^\d{6}$',
        error_messages={
            'invalid': 'OTP must contain exactly 6 digits.'
        }
    )

    session_id = serializers.UUIDField()

    def validate_phone(self, value):
        if not re.fullmatch(r'09\d{9}', value):
            raise serializers.ValidationError(
                "Phone number must be in format 09XXXXXXXXX"
            )
        return value

    def create(self, validated_data):

        phone = validated_data['phone']
        code = validated_data['code']
        session_id = validated_data['session_id']

        error = None
        result = None

        with transaction.atomic():

            # Lock the OTP record while verifying it
            otp = (
                PhoneOTP.objects
                .select_for_update()
                .filter(
                    phone=phone,
                    session_id=session_id
                )
                .first()
            )

            if otp is None:
                error = "Invalid OTP session."

            elif not otp.is_valid():
                error = "OTP has expired or is no longer valid."

            elif not check_password(code, otp.code):

                otp.attempts += 1

                if otp.attempts >= PhoneOTP.MAX_ATTEMPTS:
                    otp.is_used = True

                otp.save(update_fields=['attempts', 'is_used'])

                error = "Incorrect OTP code."

            else:
                existing_user = User.objects.filter(
                    phone=phone
                ).first()

                if existing_user and not existing_user.is_active:
                    error = "This account is inactive."

                    otp.is_used = True
                    otp.save(update_fields=['is_used'])

                else:
                    now = timezone.now()

                    # OTP can never be reused
                    otp.is_used = True
                    otp.verified_at = now

                    if existing_user:

                        existing_user.phone_verified = True
                        existing_user.phone_verified_at = now

                        existing_user.save(
                            update_fields=[
                                'phone_verified',
                                'phone_verified_at'
                            ]
                        )

                        otp.save(
                            update_fields=[
                                'is_used',
                                'verified_at'
                            ]
                        )

                        result = {
                            'user': existing_user,
                            'is_new': False
                        }

                    else:
                        # Give the new user 15 minutes to
                        # complete their registration.
                        otp.expires_at = (
                            now + timezone.timedelta(minutes=15)
                        )

                        otp.save(
                            update_fields=[
                                'is_used',
                                'verified_at',
                                'expires_at'
                            ]
                        )

                        result = {
                            'user': None,
                            'is_new': True,
                            'registration_session_id': str(
                                otp.session_id
                            )
                        }

        # Raise outside atomic so failed attempts are saved.
        if error:
            raise serializers.ValidationError(error)

        return result
