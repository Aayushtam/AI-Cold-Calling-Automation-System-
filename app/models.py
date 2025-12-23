from sqlalchemy import (
    Column,
    Integer,
    Text,
    Date,
    Numeric,
    ForeignKey,
    Boolean,
    TIMESTAMP,
)
from app.db import Base


class Hotel(Base):
    __tablename__ = "hotels"

    id = Column(Integer, primary_key=True)
    name = Column(Text, nullable=False)
    address = Column(Text)
    city = Column(Text)
    country = Column(Text)
    timezone = Column(Text)
    created_at = Column(TIMESTAMP)


class RoomType(Base):
    __tablename__ = "room_types"

    id = Column(Integer, primary_key=True)
    hotel_id = Column(Integer, ForeignKey("hotels.id"))
    name = Column(Text, nullable=False)
    capacity = Column(Integer, nullable=False)
    base_price = Column(Numeric(10, 2), nullable=False)
    description = Column(Text)


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True)
    hotel_id = Column(Integer, ForeignKey("hotels.id"))
    room_type_id = Column(Integer, ForeignKey("room_types.id"))
    room_number = Column(Text, nullable=False)
    floor = Column(Integer)
    status = Column(Text)


class Guest(Base):
    __tablename__ = "guests"

    id = Column(Integer, primary_key=True)
    full_name = Column(Text, nullable=False)
    email = Column(Text)
    phone = Column(Text)
    id_document = Column(Text)
    created_at = Column(TIMESTAMP)


class Booking(Base):
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True)
    hotel_id = Column(Integer, ForeignKey("hotels.id"))
    guest_id = Column(Integer, ForeignKey("guests.id"))
    check_in = Column(Date, nullable=False)
    check_out = Column(Date, nullable=False)
    status = Column(Text)
    total_amount = Column(Numeric(10, 2))
    created_at = Column(TIMESTAMP)


class BookingRoom(Base):
    __tablename__ = "booking_rooms"

    booking_id = Column(
        Integer,
        ForeignKey("bookings.id", ondelete="CASCADE"),
        primary_key=True,
    )
    room_id = Column(
        Integer,
        ForeignKey("rooms.id"),
        primary_key=True,
    )
    price_per_night = Column(Numeric(10, 2))


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"))
    amount = Column(Numeric(10, 2))
    payment_method = Column(Text)
    payment_status = Column(Text)
    transaction_ref = Column(Text)
    paid_at = Column(TIMESTAMP)


class Service(Base):
    __tablename__ = "services"

    id = Column(Integer, primary_key=True)
    hotel_id = Column(Integer, ForeignKey("hotels.id"))
    name = Column(Text, nullable=False)
    price = Column(Numeric(10, 2))
    description = Column(Text)


class ServiceOrder(Base):
    __tablename__ = "service_orders"

    id = Column(Integer, primary_key=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"))
    service_id = Column(Integer, ForeignKey("services.id"))
    quantity = Column(Integer)
    total_price = Column(Numeric(10, 2))
    status = Column(Text)
    ordered_at = Column(TIMESTAMP)


class Staff(Base):
    __tablename__ = "staff"

    id = Column(Integer, primary_key=True)
    hotel_id = Column(Integer, ForeignKey("hotels.id"))
    full_name = Column(Text, nullable=False)
    role = Column(Text)
    active = Column(Boolean)


class HousekeepingTask(Base):
    __tablename__ = "housekeeping_tasks"

    id = Column(Integer, primary_key=True)
    room_id = Column(Integer, ForeignKey("rooms.id"))
    staff_id = Column(Integer, ForeignKey("staff.id"))
    task_date = Column(Date)
    status = Column(Text)


class McpAuditLog(Base):
    __tablename__ = "mcp_audit_logs"

    id = Column(Integer, primary_key=True)
    tool_name = Column(Text)
    input_payload = Column(Text)
    output_payload = Column(Text)
    invoked_by = Column(Text)
    invoked_at = Column(TIMESTAMP)
