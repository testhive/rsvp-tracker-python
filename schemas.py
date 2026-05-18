from pydantic import BaseModel, EmailStr
from typing import Optional, List
import datetime

class RsvpBase(BaseModel):
    guest_name: str
    email: EmailStr
    dietary_restrictions: Optional[str] = None
    bringing_plus_one: bool = False

class RsvpCreate(RsvpBase):
    pass

class Rsvp(RsvpBase):
    id: int
    event_id: int

    class Config:
        from_attributes = True

class EventBase(BaseModel):
    title: str
    date: datetime.datetime
    capacity: int

class EventCreate(EventBase):
    pass

class Event(EventBase):
    id: int
    rsvps: List[Rsvp] = []

    class Config:
        from_attributes = True
