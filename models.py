from sqlalchemy import Boolean, Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from database import Base
import datetime

class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True, nullable=False)
    date = Column(DateTime, default=datetime.datetime.now(datetime.timezone.utc), nullable=False)
    capacity = Column(Integer, nullable=False)

    rsvps = relationship("Rsvp", back_populates="event", cascade="all, delete-orphan")

    def available_capacity(self):
        spots_taken = sum(2 if rsvp.bringing_plus_one else 1 for rsvp in self.rsvps)
        return self.capacity - spots_taken

class Rsvp(Base):
    __tablename__ = "rsvps"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    guest_name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    dietary_restrictions = Column(String, nullable=True)
    bringing_plus_one = Column(Boolean, default=False)

    event = relationship("Event", back_populates="rsvps")
