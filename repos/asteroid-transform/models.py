from typing import Optional
from pydantic import BaseModel


class AsteroidModel(BaseModel):
    id: str
    name: str
    magnitude: Optional[float] = None
    hazardous: bool
    approach_date: str
    velocity: float
    miss_distance: float
    orbiting_body: str
