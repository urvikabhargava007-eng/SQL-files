from fastapi import FastAPI, Depends, Response, status
from sqlmodel import SQLModel, Field, create_engine, select, Session
from pydantic import BaseModel
from pydantic import Field as Pyd_field
import bcrypt
import jwt
from datetime import datetime, timedelta


class ReceptionStaff(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    username: str = Field(nullable=False, unique=True, min_length=3, max_length=50)
    password: str = Field(nullable=False)
    role: str = Field(default="receptionist", nullable=False, max_length=30)


class HotelRoom(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    room_number: str = Field(nullable=False, unique=True, min_length=1, max_length=15)
    room_type: str = Field(nullable=False, min_length=2, max_length=40)
    price: float = Field(nullable=False, gt=0)
    is_occupied: bool = Field(default=False, nullable=False)
    guest_name: str = Field(default=None, nullable=True, max_length=80)


my_secret_key = "catalystprogrammers"

engine = create_engine("sqlite:///hotel_rooms.db")


def tr_func():
    with Session(engine) as db:
        yield db


SQLModel.metadata.create_all(engine)

app = FastAPI()


class RegisterStaff(BaseModel):
    username: str = Pyd_field(min_length=3, max_length=50)
    password: str = Pyd_field(min_length=6)
    role: str = Pyd_field(default="receptionist", min_length=3, max_length=30)


class AuthInfo(BaseModel):
    username: str = Pyd_field(min_length=3, max_length=50)
    password: str = Pyd_field(min_length=6)


class CreateRoom(BaseModel):
    room_number: str = Pyd_field(min_length=1, max_length=15)
    room_type: str = Pyd_field(min_length=2, max_length=40)
    price: float = Pyd_field(gt=0)


class CheckInRequest(BaseModel):
    guest_name: str = Pyd_field(min_length=1, max_length=80)


class UpdateRoomRequest(BaseModel):
    room_type: str = Pyd_field(default=None, min_length=2, max_length=40)
    price: float = Pyd_field(default=None, gt=0)


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/register_staff")
def register_staff(staff_data: RegisterStaff, res: Response, db: Session = Depends(tr_func)):
    try:
        staff = ReceptionStaff(
            username=staff_data.username,
            password=bcrypt.hashpw(staff_data.password.encode(), bcrypt.gensalt()),
            role=staff_data.role,
        )
        db.add(staff)
        db.commit()
        db.refresh(staff)

        res.status_code = status.HTTP_201_CREATED
        return {
            "Status": True,
            "Message": "Staff registered successfully.",
        }
    except:
        res.status_code = status.HTTP_400_BAD_REQUEST
        return {
            "Status": False,
            "Message": "Staff registration failed. Username may already exist.",
        }


@app.post("/login")
def login(user_info: AuthInfo, resp: Response, db: Session = Depends(tr_func)):
    user_info_from_db = db.exec(
        select(ReceptionStaff).filter(ReceptionStaff.username == user_info.username)
    ).one_or_none()
    if not user_info_from_db:
        resp.status_code = status.HTTP_401_UNAUTHORIZED
        return {
            "Status": False,
            "access_token": "",
            "Message": "Invalid username or password.",
        }

    if bcrypt.checkpw(user_info.password.encode(), user_info_from_db.password.encode()):
        data = {
            "username": user_info_from_db.username,
            "role": user_info_from_db.role,
            "exp": datetime.now() + timedelta(minutes=30),
        }
        token = jwt.encode(data, my_secret_key, "HS256")
        return {
            "Status": True,
            "access_token": token,
            "Message": "Login successful.",
        }
    else:
        resp.status_code = status.HTTP_401_UNAUTHORIZED
        return {
            "Status": False,
            "Message": "Invalid username or password.",
        }


@app.post("/add_room")
def add_room(room_data: CreateRoom, res: Response, db: Session = Depends(tr_func)):
    try:
        room = HotelRoom(
            room_number=room_data.room_number.strip(),
            room_type=room_data.room_type.strip(),
            price=room_data.price,
            is_occupied=False,
            guest_name=None,
        )
        db.add(room)
        db.commit()
        db.refresh(room)

        res.status_code = status.HTTP_201_CREATED
        return {
            "Status": True,
            "Message": "Room added successfully.",
            "data": {
                "id": room.id,
                "room_number": room.room_number,
                "room_type": room.room_type,
                "price": room.price,
                "is_occupied": room.is_occupied,
                "guest_name": room.guest_name,
            },
        }
    except:
        res.status_code = status.HTTP_400_BAD_REQUEST
        return {
            "Status": False,
            "Message": "Room creation failed. Room number may already exist.",
        }


@app.get("/get_rooms")
def get_rooms(db: Session = Depends(tr_func)):
    rooms = db.exec(select(HotelRoom)).all()
    data = [
        {
            "id": room.id,
            "room_number": room.room_number,
            "room_type": room.room_type,
            "price": room.price,
            "is_occupied": room.is_occupied,
            "guest_name": room.guest_name,
        }
        for room in rooms
    ]
    return {
        "Status": True,
        "Message": "Rooms retrieved successfully.",
        "data": data,
    }


@app.get("/get_room/{room_number}")
def get_room(room_number: str, res: Response, db: Session = Depends(tr_func)):
    room = db.exec(
        select(HotelRoom).filter(HotelRoom.room_number == room_number)
    ).one_or_none()
    if room:
        return {
            "Status": True,
            "Message": "Room found successfully.",
            "data": {
                "id": room.id,
                "room_number": room.room_number,
                "room_type": room.room_type,
                "price": room.price,
                "is_occupied": room.is_occupied,
                "guest_name": room.guest_name,
            },
        }
    else:
        res.status_code = status.HTTP_404_NOT_FOUND
        return {
            "Status": False,
            "Message": "Room not found.",
        }


@app.post("/check_in/{room_number}")
def check_in_room(room_number: str, req_data: CheckInRequest, res: Response, db: Session = Depends(tr_func)):
    room = db.exec(
        select(HotelRoom).filter(HotelRoom.room_number == room_number)
    ).one_or_none()
    if not room:
        res.status_code = status.HTTP_404_NOT_FOUND
        return {
            "Status": False,
            "Message": "Room not found.",
        }

    if room.is_occupied:
        res.status_code = status.HTTP_400_BAD_REQUEST
        return {
            "Status": False,
            "Message": f"Room {room.room_number} is already occupied by {room.guest_name}.",
        }

    room.guest_name = req_data.guest_name.strip()
    room.is_occupied = True
    db.add(room)
    db.commit()
    db.refresh(room)

    return {
        "Status": True,
        "Message": f"Guest {room.guest_name} checked into room {room.room_number}.",
        "data": {
            "id": room.id,
            "room_number": room.room_number,
            "room_type": room.room_type,
            "price": room.price,
            "is_occupied": room.is_occupied,
            "guest_name": room.guest_name,
        },
    }


@app.post("/check_out/{room_number}")
def check_out_room(room_number: str, res: Response, db: Session = Depends(tr_func)):
    room = db.exec(
        select(HotelRoom).filter(HotelRoom.room_number == room_number)
    ).one_or_none()
    if not room:
        res.status_code = status.HTTP_404_NOT_FOUND
        return {
            "Status": False,
            "Message": "Room not found.",
        }

    if not room.is_occupied:
        res.status_code = status.HTTP_400_BAD_REQUEST
        return {
            "Status": False,
            "Message": f"Room {room.room_number} is already vacant.",
        }

    former_guest = room.guest_name
    room.guest_name = None
    room.is_occupied = False
    db.add(room)
    db.commit()
    db.refresh(room)

    return {
        "Status": True,
        "Message": f"Guest {former_guest} checked out of room {room.room_number}.",
        "data": {
            "id": room.id,
            "room_number": room.room_number,
            "room_type": room.room_type,
            "price": room.price,
            "is_occupied": room.is_occupied,
            "guest_name": room.guest_name,
        },
    }


@app.patch("/update_room/{room_number}")
def update_room_info(room_number: str, req_data: UpdateRoomRequest, res: Response, db: Session = Depends(tr_func)):
    room = db.exec(
        select(HotelRoom).filter(HotelRoom.room_number == room_number)
    ).one_or_none()
    if not room:
        res.status_code = status.HTTP_404_NOT_FOUND
        return {
            "Status": False,
            "Message": "Room not found.",
        }

    if req_data.room_type is not None:
        room.room_type = req_data.room_type.strip()

    if req_data.price is not None:
        room.price = req_data.price

    db.add(room)
    db.commit()
    db.refresh(room)

    return {
        "Status": True,
        "Message": f"Room {room.room_number} updated successfully.",
        "data": {
            "id": room.id,
            "room_number": room.room_number,
            "room_type": room.room_type,
            "price": room.price,
            "is_occupied": room.is_occupied,
            "guest_name": room.guest_name,
        },
    }


@app.delete("/delete_room/{room_number}")
def delete_room(room_number: str, res: Response, db: Session = Depends(tr_func)):
    room = db.exec(
        select(HotelRoom).filter(HotelRoom.room_number == room_number)
    ).one_or_none()
    if not room:
        res.status_code = status.HTTP_404_NOT_FOUND
        return {
            "Status": False,
            "Message": "Room not found.",
        }

    if room.is_occupied:
        res.status_code = status.HTTP_400_BAD_REQUEST
        return {
            "Status": False,
            "Message": "Cannot delete an occupied room. Check out the guest first.",
        }

    db.delete(room)
    db.commit()
    return {
        "Status": True,
        "Message": f"Room {room_number} deleted successfully.",
    }