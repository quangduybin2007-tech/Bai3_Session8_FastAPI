from datetime import date
from enum import Enum
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Path, Query, Response, status
from pydantic import BaseModel, Field

app = FastAPI(title="Co-working Space Booking API")


class DeskStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    MAINTENANCE = "MAINTENANCE"


class PaymentStatus(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    CANCELLED = "CANCELLED"


class DeskBase(BaseModel):
    desk_number: str = Field(..., description="Mã số bàn, không được trùng lặp")
    zone: str = Field(..., description="Khu vực đặt bàn")
    price_per_day: float = Field(..., gt=0, description="Giá thuê phải lớn hơn 0")
    status: DeskStatus = Field(default=DeskStatus.AVAILABLE)


class DeskResponse(DeskBase):
    id: int


class BookingCreate(BaseModel):
    desk_id: int = Field(..., description="ID của bàn làm việc")
    customer_name: str = Field(..., description="Tên khách hàng")
    booking_date: date = Field(..., description="Ngày đặt bàn (YYYY-MM-DD)")
    payment_status: PaymentStatus = Field(default=PaymentStatus.PENDING)


class BookingResponse(BookingCreate):
    id: int


desks = [
    {
        "id": 1,
        "desk_number": "DSK-A-01",
        "zone": "Zone A - Quiet Space",
        "price_per_day": 150000.0,
        "status": "AVAILABLE",
    },
    {
        "id": 2,
        "desk_number": "DSK-B-02",
        "zone": "Zone B - Creative",
        "price_per_day": 200000.0,
        "status": "AVAILABLE",
    },
    {
        "id": 3,
        "desk_number": "DSK-C-03",
        "zone": "Zone C - Panoramic",
        "price_per_day": 250000.0,
        "status": "MAINTENANCE",
    },
]

bookings = [
    {
        "id": 1,
        "desk_id": 1,
        "customer_name": "Nguyen Van A",
        "booking_date": "2026-07-01",
        "payment_status": "PAID",
    }
]


@app.post("/desks", response_model=DeskResponse, status_code=status.HTTP_201_CREATED)
def create_desk(desk_in: DeskBase):
    if any(
        d["desk_number"].upper() == desk_in.desk_number.upper() for d in desks
    ):
        raise HTTPException(
            status_code=400, detail="Desk number already exists."
        )

    new_id = max([d["id"] for d in desks], default=0) + 1
    new_desk = desk_in.model_dump()
    new_desk["id"] = new_id

    desks.append(new_desk)
    return new_desk


@app.get("/desks", response_model=List[DeskResponse])
def get_all_desks(
    zone_keyword: Optional[str] = Query(None),
    max_price: Optional[float] = Query(None),
    status: Optional[DeskStatus] = Query(None),
):
    filtered_desks = desks

    if zone_keyword:
        filtered_desks = [
            d
            for d in filtered_desks
            if zone_keyword.lower() in d["zone"].lower()
        ]

    if max_price is not None:
        filtered_desks = [
            d for d in filtered_desks if d["price_per_day"] <= max_price
        ]

    if status:
        filtered_desks = [d for d in filtered_desks if d["status"] == status]

    return filtered_desks


@app.get("/desks/{desk_id}", response_model=DeskResponse)
def get_desk_by_id(desk_id: int = Path(...)):
    for d in desks:
        if d["id"] == desk_id:
            return d
    raise HTTPException(status_code=404, detail="Desk not found")


@app.put("/desks/{desk_id}", response_model=DeskResponse)
def update_desk(desk_id: int, desk_in: DeskBase):
    desk_to_update = None
    for d in desks:
        if d["id"] == desk_id:
            desk_to_update = d
            break

    if not desk_to_update:
        raise HTTPException(status_code=404, detail="Desk not found")

    if any(
        d["desk_number"].upper() == desk_in.desk_number.upper()
        and d["id"] != desk_id
        for d in desks
    ):
        raise HTTPException(
            status_code=400, detail="Desk number already exists."
        )

    desk_to_update.update(desk_in.model_dump())
    return desk_to_update


@app.delete("/desks/{desk_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_desk(desk_id: int):
    global desks
    desk_exists = any(d["id"] == desk_id for d in desks)

    if not desk_exists:
        raise HTTPException(status_code=404, detail="Desk not found")

    desks = [d for d in desks if d["id"] != desk_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/bookings",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_booking(booking_in: BookingCreate):
    target_desk = next((d for d in desks if d["id"] == booking_in.desk_id), None)
    if not target_desk:
        raise HTTPException(
            status_code=400, detail="The selected desk_id does not exist."
        )

    if target_desk["status"] != DeskStatus.AVAILABLE:
        raise HTTPException(
            status_code=400,
            detail=f"This desk is currently {target_desk['status']} and cannot be booked.",
        )

    input_date_str = booking_in.booking_date.strftime("%Y-%m-%d")
    is_overbooked = any(
        b["desk_id"] == booking_in.desk_id
        and str(b["booking_date"]) == input_date_str
        for b in bookings
    )

    if is_overbooked:
        raise HTTPException(
            status_code=400,
            detail="Overbooking Error: This desk has already been reserved for the selected date.",
        )

    new_booking_id = max([b["id"] for b in bookings], default=0) + 1

    new_booking = booking_in.model_dump()
    new_booking["id"] = new_booking_id
    new_booking["booking_date"] = input_date_str

    bookings.append(new_booking)
    return new_booking


@app.get("/bookings", response_model=List[BookingResponse])
def get_booking_history():
    return bookings