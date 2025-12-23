from datetime import date
from functools import wraps
import json
from mcp.server.fastmcp import FastMCP

from app.db import SessionLocal
from app import queries
from app.audit import log_mcp_action

mcp = FastMCP("hotel-mcp")


def with_db(func):
    """
    Decorator that injects a database session as the first argument.
    Uses functools.wraps to preserve the function signature for FastMCP.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        db = SessionLocal()
        try:
            result = func(db, *args, **kwargs)
            return result
        except Exception as e:
            db.rollback()
            raise e
        finally:
            db.close()

    # Remove 'db' from the wrapper's signature for FastMCP
    import inspect
    sig = inspect.signature(func)
    params = list(sig.parameters.values())[1:]  # Skip 'db' parameter
    wrapper.__signature__ = sig.replace(parameters=params)

    return wrapper


# create hotel
@mcp.tool()
@with_db
def create_hotel(
    db,
    name: str,
    city: str | None = None,
    country: str | None = None,
):
    hotel = queries.create_hotel(db, name, city, country)

    output = {"hotel_id": hotel.id}
    log_mcp_action("create_hotel", locals(), output)

    return json.dumps(output)

# add room type
@mcp.tool()
@with_db
def add_room_type(
    db,
    hotel_id: int,
    name: str,
    capacity: int,
    base_price: float,
):
    room_type = queries.create_room_type(
        db, hotel_id, name, capacity, base_price
    )

    output = {"room_type_id": room_type.id}
    log_mcp_action("add_room_type", locals(), output)

    return json.dumps(output)


# add room
@mcp.tool()
@with_db
def add_room(
    db,
    hotel_id: int,
    room_type_id: int,
    room_number: str,
    floor: int | None = None,
):
    room = queries.create_room(
        db, hotel_id, room_type_id, room_number, floor
    )

    output = {"room_id": room.id}
    log_mcp_action("add_room", locals(), output)

    return json.dumps(output)

# register guest
@mcp.tool()
@with_db
def register_guest(
    db,
    full_name: str,
    email: str | None = None,
    phone: str | None = None,
):
    guest = queries.create_guest(db, full_name, email, phone)

    output = {"guest_id": guest.id}
    log_mcp_action("register_guest", locals(), output)

    return json.dumps(output)

# find available room
@mcp.tool()
@with_db
def check_room_availability(
    db,
    hotel_id: int,
    check_in: date,
    check_out: date,
    room_type_id: int | None = None,
):
    rooms = queries.get_available_rooms(
        db, hotel_id, check_in, check_out, room_type_id
    )

    output = {"available_rooms": list(rooms)}
    log_mcp_action("check_room_availability", locals(), output)

    return json.dumps(output, default=str)

# create booking
@mcp.tool()
@with_db
def create_booking(
    db,
    hotel_id: int,
    guest_id: int,
    check_in: date,
    check_out: date,
    room_type_id: int | None = None,
):
    available_rooms = queries.get_available_rooms(
        db, hotel_id, check_in, check_out, room_type_id
    )

    if not available_rooms:
        return json.dumps({"error": "No rooms available"})

    selected_room = available_rooms[0]

    booking = queries.create_booking(
        db=db,
        hotel_id=hotel_id,
        guest_id=guest_id,
        room_id=selected_room["id"],
        check_in=check_in,
        check_out=check_out,
        price_per_night=selected_room["base_price"],
    )

    output = {
        "booking_id": booking.id,
        "room_id": selected_room["id"],
    }

    log_mcp_action("create_booking", locals(), output)

    return json.dumps(output)


# cancel booking
@mcp.tool()
@with_db
def cancel_booking(
    db,
    booking_id: int,
):
    booking = queries.cancel_booking(db, booking_id)

    if not booking:
        return json.dumps({"error": "Booking not found or not cancellable"})

    output = {"status": "cancelled", "booking_id": booking_id}
    log_mcp_action("cancel_booking", locals(), output)

    return json.dumps(output)

@mcp.tool()
@with_db
def list_hotels(db):
    """List all hotels in the database."""
    hotels = queries.get_all_hotels(db)

    if not hotels:
        return json.dumps([])

    output = [
        {"id": h.id, "name": h.name, "city": h.city, "country": h.country}
        for h in hotels
    ]

    log_mcp_action("list_hotels", {}, output)
    return json.dumps(output)