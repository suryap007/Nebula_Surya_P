from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app.services.memory_service import MemoryService

def save_preference_tool(db: Session, owner_id: str, key: str, value: str) -> Dict[str, Any]:
    try:
        service = MemoryService(db)
        pref = service.save_preference(owner_id, key, value)
        return {
            "success": True,
            "key": pref.key,
            "value": pref.value,
            "message": f"Saved preference '{pref.key}' = '{pref.value}'"
        }
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_preference_tool(db: Session, owner_id: str, key: str) -> Dict[str, Any]:
    try:
        service = MemoryService(db)
        val = service.get_preference(owner_id, key)
        return {
            "success": True,
            "key": key,
            "value": val,
            "exists": val is not None
        }
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def list_preferences_tool(db: Session, owner_id: str) -> Dict[str, Any]:
    try:
        service = MemoryService(db)
        prefs = service.list_preferences(owner_id)
        return {
            "success": True,
            "preferences": prefs
        }
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}
