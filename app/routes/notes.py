from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc
from typing import List

from app.database import get_db
from app.models import User, Note, NoteShare, NoteHistory
from app.schemas import NoteCreate, NoteUpdate, NoteResponse, NoteShareRequest, NoteHistoryResponse
from app.auth import get_current_user
from app.utils.logger import logger

router = APIRouter(tags=["Notes"])

@router.get("/notes", response_model=List[NoteResponse])
def get_notes(
    page: int = Query(1, ge=1), 
    limit: int = Query(10, ge=1, le=100), 
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    offset = (page - 1) * limit
    
    shared_note_ids = db.query(NoteShare.note_id).filter(NoteShare.shared_with_id == current_user.id).subquery()
    
    notes = db.query(Note).filter(
        or_(
            Note.owner_id == current_user.id,
            Note.id.in_(shared_note_ids)
        )
    ).order_by(desc(Note.created_at)).offset(offset).limit(limit).all()
    
    return notes

@router.post("/notes", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def create_note(note: NoteCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    new_note = Note(title=note.title, content=note.content, owner_id=current_user.id)
    db.add(new_note)
    db.commit()
    db.refresh(new_note)
    logger.info(f"Note created ID: {new_note.id} by User ID: {current_user.id}")
    return new_note

@router.get("/notes/{id}", response_model=NoteResponse)
def get_note(id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    note = db.query(Note).filter(Note.id == id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
        
    is_shared = db.query(NoteShare).filter(NoteShare.note_id == id, NoteShare.shared_with_id == current_user.id).first()
    if note.owner_id != current_user.id and not is_shared:
        raise HTTPException(status_code=403, detail="Not authorized to access this note")
        
    return note

@router.put("/notes/{id}", response_model=NoteResponse)
def update_note(id: int, note_update: NoteUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    note = db.query(Note).filter(Note.id == id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
        
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the owner can update this note")
        
    history_entry = NoteHistory(note_id=note.id, title=note.title, content=note.content)
    db.add(history_entry)
    
    if note_update.title is not None:
        note.title = note_update.title
    if note_update.content is not None:
        note.content = note_update.content
        
    db.commit()
    db.refresh(note)
    logger.info(f"Note updated ID: {note.id}")
    return note

@router.delete("/notes/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    note = db.query(Note).filter(Note.id == id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
        
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the owner can delete this note")
        
    db.delete(note)
    db.commit()
    logger.info(f"Note deleted ID: {id}")
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post("/notes/{id}/share")
def share_note(id: int, share_req: NoteShareRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    note = db.query(Note).filter(Note.id == id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
        
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the owner can share this note")
        
    if share_req.share_with_email == current_user.email:
        raise HTTPException(status_code=400, detail="Cannot share note with yourself")
        
    target_user = db.query(User).filter(User.email == share_req.share_with_email).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User to share with not found")
        
    existing_share = db.query(NoteShare).filter(NoteShare.note_id == id, NoteShare.shared_with_id == target_user.id).first()
    if existing_share:
        raise HTTPException(status_code=400, detail="Note is already shared with this user")
        
    new_share = NoteShare(note_id=id, shared_with_id=target_user.id)
    db.add(new_share)
    db.commit()
    logger.info(f"Note ID {id} shared with {target_user.email}")
    return {"message": "Note shared successfully"}

@router.get("/notes/{id}/history", response_model=List[NoteHistoryResponse])
def get_note_history(id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    note = db.query(Note).filter(Note.id == id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
        
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the owner can view history")
        
    history = db.query(NoteHistory).filter(NoteHistory.note_id == id).order_by(desc(NoteHistory.edited_at)).all()
    return history

@router.get("/search", response_model=List[NoteResponse])
def search_notes(q: str = Query(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """PostgreSQL Full-Text Search on Title and Content"""
    shared_note_ids = db.query(NoteShare.note_id).filter(NoteShare.shared_with_id == current_user.id).subquery()
    
    notes = db.query(Note).filter(
        or_(Note.owner_id == current_user.id, Note.id.in_(shared_note_ids)),
        or_(Note.title.match(q), Note.content.match(q))
    ).all()
    
    return notes
