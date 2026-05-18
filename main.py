from fastapi import FastAPI, Depends, HTTPException, Request, Form, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import List

import models
import schemas
from database import engine, get_db

# Create db tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="RSVP Tracker (FastAPI + HTMX)")
templates = Jinja2Templates(directory="templates")

# -----------------
# API ENDPOINTS
# -----------------

@app.get("/api/v1/events", response_model=List[schemas.Event])
def read_events(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    events = db.query(models.Event).offset(skip).limit(limit).all()
    return events

@app.post("/api/v1/events", response_model=schemas.Event, status_code=201)
def create_event(event: schemas.EventCreate, db: Session = Depends(get_db)):
    db_event = models.Event(**event.model_dump())
    db.add(db_event)
    db.commit()
    db.refresh(db_event)
    return db_event

@app.get("/api/v1/events/{event_id}", response_model=schemas.Event)
def read_event(event_id: int, db: Session = Depends(get_db)):
    db_event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if db_event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return db_event

@app.get("/api/v1/events/{event_id}/rsvps", response_model=List[schemas.Rsvp])
def read_rsvps(event_id: int, db: Session = Depends(get_db)):
    db_event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not db_event:
        raise HTTPException(status_code=404, detail="Event not found")
    return db_event.rsvps

@app.post("/api/v1/events/{event_id}/rsvps", response_model=schemas.Rsvp, status_code=201)
def create_rsvp(event_id: int, rsvp: schemas.RsvpCreate, db: Session = Depends(get_db)):
    db_event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not db_event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    spots_needed = 2 if rsvp.bringing_plus_one else 1
    if db_event.available_capacity() < spots_needed:
        raise HTTPException(status_code=422, detail="Event is at capacity or cannot accommodate the requested number of guests.")

    db_rsvp = models.Rsvp(**rsvp.model_dump(), event_id=event_id)
    db.add(db_rsvp)
    db.commit()
    db.refresh(db_rsvp)
    return db_rsvp

# -----------------
# HTML / HTMX UI ENDPOINTS
# -----------------

@app.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    events = db.query(models.Event).all()
    return templates.TemplateResponse(request=request, name="events/index.html", context={"request": request, "events": events})

@app.get("/events/{event_id}", response_class=HTMLResponse)
def show_event(request: Request, event_id: int, db: Session = Depends(get_db)):
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return templates.TemplateResponse(request=request, name="events/show.html", context={"request": request, "event": event})

@app.post("/events/{event_id}/rsvps", response_class=HTMLResponse)
def htmx_create_rsvp(
    request: Request,
    event_id: int,
    guest_name: str = Form(...),
    email: str = Form(...),
    dietary_restrictions: str = Form(""),
    bringing_plus_one: bool = Form(False),
    db: Session = Depends(get_db)
):
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    spots_needed = 2 if bringing_plus_one else 1
    if event.available_capacity() < spots_needed:
        # Return form with error
        return templates.TemplateResponse(request=request, name="rsvps/form.html", context={
            "request": request, 
            "event": event,
            "error": "Event is at capacity or cannot accommodate the requested number of guests.",
            "guest_name": guest_name,
            "email": email,
            "dietary_restrictions": dietary_restrictions,
            "bringing_plus_one": bringing_plus_one
        })
    
    # Save RSVP
    db_rsvp = models.Rsvp(
        event_id=event_id,
        guest_name=guest_name,
        email=email,
        dietary_restrictions=dietary_restrictions,
        bringing_plus_one=bringing_plus_one
    )
    db.add(db_rsvp)
    db.commit()
    db.refresh(db_rsvp)
    
    # Render successful RSVP item, plus OOB swap for capacity update and fresh form
    return templates.TemplateResponse(request=request, name="rsvps/success_stream.html", context={
        "request": request, 
        "event": event, 
        "rsvp": db_rsvp
    })

@app.post("/events", response_class=HTMLResponse)
def htmx_create_event(
    request: Request,
    title: str = Form(...),
    date: str = Form(...),
    capacity: int = Form(...),
    db: Session = Depends(get_db)
):
    import datetime
    try:
        dt = datetime.datetime.fromisoformat(date)
    except ValueError:
        dt = datetime.datetime.now(datetime.timezone.utc)
    
    db_event = models.Event(title=title, date=dt, capacity=capacity)
    db.add(db_event)
    db.commit()
    db.refresh(db_event)
    
    return templates.TemplateResponse(request=request, name="events/event_item.html", context={
        "request": request,
        "event": db_event
    })

@app.delete("/events/{event_id}", response_class=HTMLResponse)
def htmx_delete_event(request: Request, event_id: int, db: Session = Depends(get_db)):
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if event:
        db.delete(event)
        db.commit()
    if "events/" in request.headers.get("referer", ""):
        return Response(status_code=200, headers={"HX-Redirect": "/"})
    return ""

@app.delete("/events/{event_id}/rsvps/{rsvp_id}", response_class=HTMLResponse)
def htmx_delete_rsvp(request: Request, event_id: int, rsvp_id: int, db: Session = Depends(get_db)):
    rsvp = db.query(models.Rsvp).filter(models.Rsvp.id == rsvp_id).first()
    if rsvp:
        db.delete(rsvp)
        db.commit()
    
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if event:
        return f"""
        <span id="available_capacity" class="badge" hx-swap-oob="true">{event.available_capacity()}</span>
        """
    return ""
