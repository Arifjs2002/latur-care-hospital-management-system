"""
activity.py
-----------
Read access to the activity log (written by BaseModel.log()).
"""

from models.base import BaseModel


class Activity(BaseModel):
    def get_recent(self, limit=8):
        return self.db.fetch_all(
            "SELECT * FROM activity_log ORDER BY log_id DESC LIMIT ?", (limit,))
