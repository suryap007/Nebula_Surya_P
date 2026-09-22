from typing import Dict, Optional, List
from sqlalchemy.orm import Session
from app.db.models import Preference

class MemoryService:
    def __init__(self, db: Session):
        self.db = db

    def save_preference(self, owner_id: str, key: str, value: str) -> Preference:
        owner_id_str = str(owner_id)
        key_str = key.strip().lower()

        pref = self.db.query(Preference).filter(
            Preference.owner_id == owner_id_str,
            Preference.key == key_str
        ).first()

        if pref:
            pref.value = value.strip()
        else:
            pref = Preference(
                owner_id=owner_id_str,
                key=key_str,
                value=value.strip()
            )
            self.db.add(pref)

        self.db.commit()
        self.db.refresh(pref)
        return pref

    def get_preference(self, owner_id: str, key: str, default: Optional[str] = None) -> Optional[str]:
        owner_id_str = str(owner_id)
        key_str = key.strip().lower()

        pref = self.db.query(Preference).filter(
            Preference.owner_id == owner_id_str,
            Preference.key == key_str
        ).first()

        return pref.value if pref else default

    def list_preferences(self, owner_id: str) -> Dict[str, str]:
        owner_id_str = str(owner_id)
        prefs = self.db.query(Preference).filter(Preference.owner_id == owner_id_str).all()
        return {p.key: p.value for p in prefs}
