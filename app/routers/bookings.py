"""
bookings.py: API đặt vé, tra cứu và hủy vé (khách không cần đăng nhập).
  POST /api/bookings                 đặt vé
  GET  /api/bookings/{code}          tra cứu theo mã vé
  GET  /api/bookings?phone=...       tra cứu theo số điện thoại
  POST /api/bookings/{code}/cancel   hủy vé
"""
from fastapi import APIRouter, Query, Request

from app.schemas import BookingRequest, check_phone
from app.security import client_ip, rate_limit
from app.services import booking_service
from app.utils import error

router = APIRouter(prefix="/api/bookings", tags=["Đặt vé"])


@router.post("", status_code=201)
def create_booking(body: BookingRequest, request: Request):
    rate_limit("booking:" + client_ip(request), limit=20, window_seconds=600)
    return booking_service.create_booking(body)


@router.get("")
def find_by_phone(request: Request, phone: str = Query(..., max_length=10)):
    rate_limit("lookup:" + client_ip(request), limit=30, window_seconds=300)
    try:
        phone = check_phone(phone)
    except ValueError as e:
        raise error(400, str(e))
    return booking_service.find_bookings_by_phone(phone)


@router.get("/{code}")
def get_booking(code: str, request: Request):
    rate_limit("lookup:" + client_ip(request), limit=30, window_seconds=300)
    return booking_service.get_booking(code)


@router.post("/{code}/cancel")
def cancel_booking(code: str, request: Request):
    rate_limit("cancel:" + client_ip(request), limit=10, window_seconds=300)
    return booking_service.cancel_booking(code)
