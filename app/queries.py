from datetime import date
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import (
    Hotel,
    RoomType,
    Room,
    Guest,
    Booking,
    BookingRoom,
)


def create_hotel(db: Session, name: str, city: str | None = None, country: str | None = None):
    hotel = Hotel(name=name, city=city, country=country)
    db.add(hotel)
    db.commit()
    db.refresh(hotel)
    return hotel

def create_room_type(db: Session, hotel_id: int, name: str, capacity: int, base_price: float):
    room_type = RoomType(hotel_id=hotel_id, name=name, capacity=capacity, base_price=base_price)
    db.add(room_type)
    db.commit()
    db.refresh(room_type)
    return room_type

def create_room(db: Session, hotel_id: int, room_type_id: int, room_number: str, floor: int | None = None):
    room = Room(hotel_id=hotel_id, room_type_id=room_type_id, room_number=room_number, floor=floor, status="available")
    db.add(room)
    db.commit()
    db.refresh(room)
    return room

def create_guest(
    db: Session,
    full_name: str,
    email: str | None = None,
    phone: str | None = None,
):
    guest = Guest(
        full_name=full_name,
        email=email,
        phone=phone,
    )
    db.add(guest)
    db.commit()
    db.refresh(guest)
    return guest


def get_available_rooms(
    db: Session,
    hotel_id: int,
    check_in: date,
    check_out: date,
    room_type_id: int | None = None,
):
    sql = text("""
        SELECT
            r.id,
            r.room_number,
            rt.name AS room_type,
            rt.base_price
        FROM rooms r
        JOIN room_types rt ON r.room_type_id = rt.id
        WHERE
            r.hotel_id = :hotel_id
            AND r.status = 'available'
            AND (:room_type_id IS NULL OR r.room_type_id = :room_type_id)
            AND NOT EXISTS (
                SELECT 1
                FROM bookings b
                JOIN booking_rooms br ON br.booking_id = b.id
                WHERE
                    br.room_id = r.id
                    AND b.status IN ('confirmed', 'checked_in')
                    AND daterange(b.check_in, b.check_out, '[]')
                        && daterange(:check_in, :check_out, '[]')
            )
        ORDER BY rt.base_price ASC
    """)

    result = db.execute(
        sql,
        {
            "hotel_id": hotel_id,
            "check_in": check_in,
            "check_out": check_out,
            "room_type_id": room_type_id,
        },
    )

    return result.mappings().all()


def create_booking(db: Session, hotel_id: int, guest_id: int, room_id: int, check_in: date, check_out: date, price_per_night: float):
    booking = Booking(hotel_id=hotel_id, guest_id=guest_id, check_in=check_in, check_out=check_out, status="confirmed")
    db.add(booking)
    db.flush()

    booking_room = BookingRoom(booking_id=booking.id, room_id=room_id, price_per_night=price_per_night)
    db.add(booking_room)

    db.commit()
    db.refresh(booking)

    return booking


def cancel_booking(db: Session, booking_id: int,):
    booking = db.query(Booking).filter(Booking.id == booking_id, Booking.status.in_(["pending", "confirmed"])).first()

    if not booking:
        return None

    booking.status = "cancelled"
    db.commit()
    return booking

def get_all_hotels(db: Session):
    return db.query(Hotel).all()
